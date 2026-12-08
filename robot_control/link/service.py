"""Romo inside the cell's process: TCP dialogue and shared top-camera pictures.

Without an automation coordinator the arm stays locked. With one, new tasks are allowed only in our free phase
and our granted deposit; the page's manual motion buttons remain refused.

Commands come from the page in memory (same process): nothing survives a restart.
"""

from __future__ import annotations

import ipaddress
import json
import queue
import select
import socket
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from robot_control.link import romo_zero, tcp
from robot_control.link.panel import (
    OFFER_LIFE_S,
    Offer,
    PanelCommand,
    Pose,
    accept_command,
    arm_is_at_rest,
    confirmable,
    to_measure_picture,
    zone_owner,
)
from robot_control.link.protocol import TERMINAL, Phase, State

__all__ = ["CONFIG_FILE", "RomoLink", "arm_is_at_rest", "camera_measure", "fresh_pictures"]

PROJECT = Path(__file__).resolve().parents[2]
CONFIG_FILE = PROJECT / "robot_control_data" / "link" / "config.json"      # this PC's address, never in Git
PICTURES = 7
PICTURE_TIMEOUT_S = 4.0
ASKING = (Phase.DEPOSE, Phase.CORRECTION)

Picture = npt.NDArray[np.uint8]
Measure = Callable[[str, list[Picture]], Pose]


def fresh_pictures(bridge: Any, after: int, timeout_s: float = PICTURE_TIMEOUT_S) -> list[Picture]:
    """PICTURES different pictures of the cell's top camera, all taken after picture number `after`. ValueError when
    the camera does not give them in time (stopped or frozen)."""
    pictures: list[Picture] = []
    seen = after
    end = time.monotonic() + timeout_s
    while len(pictures) < PICTURES:
        if time.monotonic() > end:
            raise ValueError("la caméra du dessus ne donne pas de nouvelles images (arrêtée ou figée)")
        count = bridge.frame_count
        if count > seen and bridge.frames:
            seen = count
            picture = np.array(bridge.frames[-1])
            if not pictures or not np.array_equal(picture, pictures[-1]):
                pictures.append(picture)
        time.sleep(0.005)
    return pictures


def camera_measure(log: Callable[[str], None] | None = None) -> Measure:
    """The measure of scripts/camera_romo.py applied to the cell's pictures. The empty-mat picture and the red dot are
    read again each time. `log` receives what the operator needs to judge the angle (pictures, strength)."""
    from robot_control.link import camera_pose
    from robot_control.target.live_scene import load_empty_cells
    from robot_control.twin.store import load_twin_cameras

    stored = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json")
    nominal = stored.cameras["dessus"]

    def measure(shape: str, pictures: list[Picture]) -> Pose:
        empty = load_empty_cells().get("dessus")
        if empty is None:
            raise camera_pose.MeasureRefused("pas de photo du tapis vide")
        origin = camera_pose.load_origin()
        frames = []
        for rgb in pictures:
            picture = to_measure_picture(rgb)
            camera_pose.check_resolution((picture.shape[1], picture.shape[0]), (nominal.width, nominal.height))
            camera = camera_pose.camera_from_picture(picture, nominal, stored.layout)
            detected = camera_pose.detect_pieces(picture, empty, camera, origin)
            camera_pose.validate_frame(detected, shape, origin, len(frames) + 1)
            frames.append(detected)
        proposal = camera_pose.pose_from_detections(frames, shape, origin)
        if log is not None:
            log(f"Mesure caméra {shape} : {camera_pose.command_line(proposal)} ; {camera_pose.angle_note(proposal)}")
        return proposal.pose

    return measure


def _address(host: Any, port: Any) -> tuple[str, int] | None:
    try:
        address = ipaddress.ip_address(str(host).strip())
        number = int(port)
    except (ValueError, TypeError):
        return None
    if isinstance(port, bool) or address.is_unspecified or address.version != 4 or not 1 <= number <= 65535:
        return None
    return str(address), number


def _icmp_ping(host: str) -> bool:
    """One echo request, one second at most (the system's ping: no admin rights needed)."""
    options = ["-n", "1", "-w", "1000"] if sys.platform == "win32" else ["-c", "1", "-W", "1"]
    try:
        done = subprocess.run(["ping", *options, host], capture_output=True, timeout=3,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # Windows also returns 0 for "destination unreachable": only a real echo carries a TTL.
        return done.returncode == 0 and b"TTL=" in done.stdout.upper()
    except (OSError, subprocess.SubprocessError):
        return False


class RomoLink:
    def __init__(self, bridge: Any, measure: Measure, stop_robot: Callable[[], None], log: Callable[[str], None] = print,
                 config_file: Path = CONFIG_FILE, clock: Callable[[], float] = time.time,
                 zero_file: Path = romo_zero.FRAME_FILE):
        self.bridge, self.measure, self.stop_robot, self.log = bridge, measure, stop_robot, log
        self.config_file, self.clock, self.zero_file = Path(config_file), clock, Path(zero_file)
        self.peer = ""                                         # Romo's address, from its last connection
        self.diagnostic: dict[str, Any] | None = None          # the page's last "Tester Romo" answer
        self.session = uuid.uuid4().hex                        # this run of the cell, for the page's commands
        self.last_seq = 0
        self.automation = None
        self._lock = threading.RLock()
        self._command_lock = threading.Lock()                  # one command at a time (a measure takes about a second)
        self._reset()

    def _reset(self) -> None:
        self.on = False
        self.connected = False
        self.state: State | None = None
        self.offer: Offer | None = None
        self.used: set[str] = set()
        self.problem: str | None = None
        self.demand = 0
        self.entry_frame = 0
        self.connection_id = ""
        self.last_heard: float | None = None
        self.commands: queue.Queue[str] = queue.Queue()
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    # --- what the page reads --------------------------------------------------------------------------------------------
    def config(self) -> dict[str, Any]:
        try:
            data = json.loads(self.config_file.read_text(encoding="utf-8"))
            return {"host": str(data["host"]), "port": int(data["port"])}
        except (OSError, ValueError, KeyError, TypeError):
            return {"host": "", "port": ""}

    def status(self) -> dict[str, Any]:
        with self._lock:
            phase = None if self.state is None else self.state.phase
            offer = self.offer
            if offer is not None and self.clock() - offer.taken_at > OFFER_LIFE_S:
                offer = None
            return {"available": True, "session": self.session, "on": self.on, "connected": self.connected,
                    "phase": None if phase is None else phase.name, "shape": None if self.state is None else self.state.shape,
                    "zone": None if phase is None else zone_owner(phase), "problem": self.problem,
                    "automatic": self.automation is not None,
                    "awaiting": self.automation is not None and self.automation.awaiting(),
                    "offer": None if offer is None else {"id": offer.offer_id, "pose": list(offer.pose)},
                    "busy": self._command_lock.locked(), "config": self.config(), "zero": self.zero_settings(),
                    "diagnostic": self.diagnostic}

    def zero_settings(self) -> dict[str, Any]:
        config, problem = romo_zero.settings(self.zero_file)
        return {"offsets": dict(config["angle_offset_deg"]), "mode": config["angle_mode"], "problem": problem}

    # --- what the page asks ---------------------------------------------------------------------------------------------
    def command(self, body: Any) -> tuple[bool, str]:
        if not self._command_lock.acquire(blocking=False):
            if not (isinstance(body, dict) and body.get("kind") in ("fault", "off")):
                return False, "Une mesure est en cours."
            self._command_lock.acquire()                        # a fault or OFF is never lost: it waits for its turn
        try:
            command = accept_command(body, self.session, self.last_seq)
            if command is None:
                return False, "Commande ancienne ou inconnue : actualisez la page."
            self.last_seq = command.seq
            if command.kind == "on":
                return self._switch_on(body.get("host"), body.get("port"))
            if command.kind == "off":
                self.off()
                return True, ""
            if command.kind == "zero":           # Pierre's zero: allowed at any time, used from the next send
                why = romo_zero.save(body.get("offsets"), body.get("mode"), self.zero_file)
                if why is None:
                    saved = self.zero_settings()
                    self.log(f"Romo : repère de Pierre modifié depuis la page : décalages {saved['offsets']}, mode {saved['mode']}.")
                return (why is None), (why or "")
            if command.kind == "ping":
                return self._ping(body.get("romo_host"))
            if self.automation is not None and command.kind != "fault" and not (
                    command.kind in ("measure", "confirm") and self.automation.awaiting()):
                return False, "Dialogue automatique : les demandes de Romo pilotent le tri."
            return self._dialogue(command)
        finally:
            self._command_lock.release()

    def _switch_on(self, host: Any, port: Any) -> tuple[bool, str]:
        if self.on:
            return False, "Romo est déjà activé."
        saved = self.config()
        address = _address(host or saved["host"], port or saved["port"])
        if address is None:
            return False, "Donnez l'adresse Ethernet de ce PC (par exemple celle que Romo appelle) et le port."
        self.stop_robot()
        self.bridge.motion_locked.set()                         # first the lock, then the check: nothing can start in between
        start = self.bridge.frame_count
        end = time.monotonic() + 2.0
        while self.bridge.frame_count < start + 2 and time.monotonic() < end:
            time.sleep(0.01)
        if self.bridge.frame_count < start + 2 or not self.bridge.arm_at_rest:
            self.bridge.motion_locked.clear()
            return False, "Le bras doit être au repos (replié, rien en cours) pour activer Romo."
        try:
            server = tcp.listen(*address)
        except OSError as error:
            self.bridge.motion_locked.clear()
            return False, f"Impossible d'écouter sur {address[0]}:{address[1]} (adresse absente de ce PC ou port pris) : {error}"
        with self._lock:
            self._reset()
            self.on = True
            self.connection_id = uuid.uuid4().hex
        try:
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            self.config_file.write_text(json.dumps({"host": address[0], "port": address[1]}), encoding="utf-8")
        except OSError as error:
            self.log(f"Adresse Romo non enregistrée : {error}")
        self.thread = threading.Thread(target=self._run, args=(server, self.stop_event, self.commands), daemon=True,
                                       name="romo-link")
        self.thread.start()
        behavior = "Tri des non-conformes après START, demandes de pièces prioritaires." if self.automation else "Le bras reste immobile."
        self.log(f"Romo activé : en attente sur {address[0]}:{address[1]}. {behavior}")
        return True, ""

    def _run(self, server: socket.socket, stop: threading.Event, commands: queue.Queue[str]) -> None:
        try:
            with server:
                while not stop.is_set() and not select.select([server], [], [], tcp.POLL_S)[0]:
                    pass
                if stop.is_set():
                    return
                connection, peer = server.accept()
            with self._lock:
                self.connected, self.peer, self.last_heard = True, str(peer[0]), self.clock()
            tcp.run_session(connection, commands=commands, log=self._journal, on_state=self._on_state,
                            zone_clear=self._zone_clear)
        except Exception as error:  # noqa: BLE001 - the link must never take the cell down
            self._on_state(State(phase=Phase.DEFAUT))
            with self._lock:
                self.problem = f"Liaison Romo arrêtée : {error}. Vérifiez la zone, puis éteignez et réactivez Romo."
        finally:
            with self._lock:
                self.connected, self.offer = False, None

    def _zone_clear(self) -> bool:
        """Romo may enter the zone only with our arm measured at rest and no new task allowed to start."""
        return bool(self.bridge.arm_at_rest and (self.automation is None or self.bridge.motion_locked.is_set()))

    def _journal(self, line: str) -> None:
        self.last_heard = self.clock()
        if not line.startswith("... "):       # "waiting for..." is on the Romo line; the page's short journal keeps the facts
            self.log(f"Romo : {line}")

    def _on_state(self, state: State) -> None:
        with self._lock:
            previous = self.state
            self.state = state
            if previous is not None and previous.phase is state.phase and previous.shape == state.shape:
                return
            self.offer = None
            self.entry_frame = self.bridge.frame_count
            if state.phase is Phase.DEMANDEE:
                self.demand += 1
                self.problem = None
            if state.phase is Phase.DEFAUT:
                self.problem = "Défaut : vérifiez que la zone est libre, éteignez Romo, puis relancez les deux côtés."
            if self.automation is not None:
                # Free phase, granted deposit, or explicitly approved parallel trash may start a task.
                # Setting the lock does not interrupt the task already in progress.
                if (state.phase in (Phase.LIBRE, Phase.DEPOSE)
                        or getattr(self.automation, "parallel_trash_allowed", lambda state: False)(state)):
                    self.bridge.motion_locked.clear()
                else:
                    self.bridge.motion_locked.set()
                if state.phase in TERMINAL:
                    self.stop_robot()

    def _ping(self, romo_host: Any) -> tuple[bool, str]:
        """Quick diagnosis for the page: our side (port, connection, last exchange), then Romo's PC on the network."""
        lines, healthy = [], True
        saved = self.config()
        with self._lock:
            on, connected, heard, peer = self.on, self.connected, self.last_heard, self.peer
        if connected:
            age = "" if heard is None else f", dernier échange il y a {self.clock() - heard:.0f} s"
            lines.append(f"Liaison : Romo connecté depuis {peer}{age}.")
        elif on:
            lines.append(f"Liaison : port {saved['host']}:{saved['port']} ouvert, Romo pas encore connecté "
                         "(vérifiez l'adresse et le port côté Romo).")
            healthy = False
        else:
            address = _address(saved["host"], saved["port"])
            if address is None:
                lines.append("Liaison : éteinte, aucune adresse enregistrée (bouton Adresse).")
                healthy = False
            else:
                try:
                    tcp.listen(*address).close()
                    lines.append(f"Liaison : éteinte ; {address[0]}:{address[1]} est libre sur ce PC (Activer pour l'ouvrir).")
                except OSError as error:
                    lines.append(f"Liaison : {address[0]}:{address[1]} inutilisable sur ce PC (adresse absente ou port pris) : {error}")
                    healthy = False
        target = str(romo_host or "").strip() or peer
        if target:
            if _address(target, 1) is None:
                lines.append(f"Ping : {target!r} n'est pas une adresse IPv4.")
                healthy = False
            else:
                answered = _icmp_ping(target)
                lines.append(f"Ping {target} : " + ("répond." if answered else "pas de réponse (câble, réseau ou pare-feu de Romo)."))
                healthy = healthy and answered
        else:
            lines.append("Ping : adresse de Romo inconnue (donnez-la, ou elle sera retenue à sa première connexion).")
        text = " ".join(lines)
        with self._lock:
            self.diagnostic = {"ok": healthy, "text": text, "at": self.clock()}
        self.log(f"Romo test : {text}")
        return True, ""

    def off(self) -> None:
        if self.automation is not None:
            self.stop_robot()
        thread = self.thread
        if thread is not None and thread.is_alive():
            if self.connected and self.state is not None and self.state.phase not in TERMINAL:
                self.commands.put("defaut")
                thread.join(timeout=2.0)
            self.stop_event.set()
            thread.join(timeout=3.0)
        was_on = self.on
        with self._lock:
            self._reset()
        self.bridge.motion_locked.clear()
        if was_on:
            self.log("Romo éteint : port fermé.")

    def _send(self, line: str, leaving: Phase) -> tuple[bool, str]:
        self.commands.put(line)
        end = time.monotonic() + 2.0
        while time.monotonic() < end:
            with self._lock:
                if self.state is not None and self.state.phase is not leaving:
                    if self.state.phase is Phase.DEFAUT and line != "defaut":
                        return False, "Liaison en défaut : rien n'est confirmé."
                    return True, ""
            time.sleep(0.01)
        return False, "La commande n'a pas été prise en compte."

    def _measured(self, shape: str, after: int) -> Pose:
        fresh = getattr(self.measure, 'fresh', None)
        if callable(fresh):
            return fresh(shape, after)
        return self.measure(shape, fresh_pictures(self.bridge, after))

    def _dialogue(self, command: PanelCommand, *, use_stable_batch=False) -> tuple[bool, str]:
        with self._lock:
            state = self.state
        if not self.on or not self.connected or state is None or state.phase in TERMINAL:
            return False, "Pas de dialogue en cours avec Romo."
        if command.kind == "fault":
            return self._send("defaut", state.phase)
        if command.kind in ("available", "absent"):
            if state.phase is not Phase.DEMANDEE:
                return False, "Aucune demande à laquelle répondre."
            return self._send("dispo" if command.kind == "available" else "absente", state.phase)
        if state.phase not in ASKING or state.shape is None:
            return False, "Aucune position n'est attendue maintenant."
        shape, demand, correction, connection = state.shape, self.demand, state.retries, self.connection_id
        if command.kind == "measure":
            return self.measure_offer()
        if not self.bridge.arm_at_rest:                         # Romo may enter after this: our arm must be out
            return self._refuse("Bras pas au repos : rien envoyé à Romo.")
        offer = self.offer                                      # Manual confirmation remeasures; automatic stable batches are consumed immediately.
        if offer is None or offer.offer_id != command.offer_id or offer.offer_id in self.used:
            return False, "Cette mesure n'est plus valable : mesurez de nouveau."
        try:
            if use_stable_batch:
                if (self.automation is None or not getattr(self.measure,'automatic_single_batch',False)
                        or not 0 <= self.clock()-offer.taken_at <= 1.):
                    return self._refuse('Lot automatique périmé : nouvelle acquisition nécessaire.')
                again = offer.pose
            else:
                again: Pose | None = self._measured(shape, self.bridge.frame_count)
        except Exception as error:  # noqa: BLE001 - any doubt: nothing is sent
            self.log(f"Romo : seconde mesure refusée ({error})")
            again = None
        with self._lock:
            current = self.state
            if not self._zone_clear() or current is None or not confirmable(self.offer, command.offer_id, connection, self.demand, current.phase,
                                                  current.retries, self.clock(), frozenset(self.used), again):
                return self._refuse("Rien envoyé : la pièce a bougé, n'est plus nette ou la mesure est trop ancienne. "
                                    "Nouvelle mesure automatique à venir." if self.automation is not None else
                                    "Rien envoyé : mesure instable ou périmée. Mesurez de nouveau.")
            self.used.add(offer.offer_id)
            self.offer, self.problem = None, None
        word = "posee" if offer.phase is Phase.DEPOSE else "corrigee"
        config, problem = romo_zero.settings(self.zero_file)
        if problem:
            self.log(f"Romo : {problem}")
        sent = romo_zero.to_pierre(offer.shape, offer.pose, config)
        self.log(f"Romo repère de Pierre (ADR-005) : {offer.shape} mesuré X={offer.pose[0]} Y={offer.pose[1]} "
                 f"angle={offer.pose[2]}° -> envoyé X={sent[0]} Y={sent[1]} angle={sent[2]}° "
                 f"(décalage {config['angle_offset_deg'].get(offer.shape, 0)}°, mode {config['angle_mode']}).")
        return self._send(" ".join([word, *map(str, sent)]), offer.phase)

    def confirm_offer(self) -> tuple[bool, str]:
        """Consume an immediate stable automatic batch, or remeasure for manual confirmation."""
        with self._command_lock:
            offer = self.offer
            if offer is None:
                return False, "Aucune mesure à envoyer."
            return self._dialogue(PanelCommand(self.session, self.last_seq, "confirm", offer.offer_id),
                                  use_stable_batch=self.automation is not None and
                                  getattr(self.measure,'automatic_single_batch',False))

    def measure_offer(self) -> tuple[bool, str]:
        """Measure the piece and show its coordinates on the page as an offer. Nothing is sent to Romo."""
        with self._lock:
            state = self.state
            if not self.on or not self.connected or state is None or state.phase not in ASKING or state.shape is None:
                return False, "Aucune position n'est attendue maintenant."
            shape, demand, connection = state.shape, self.demand, self.connection_id
            self.offer, after = None, max(self.entry_frame, self.bridge.frame_count)
        try:
            pose = self._measured(shape, after)
        except Exception as error:  # noqa: BLE001 - any doubt: nothing is sent
            return self._refuse(f"Mesure en attente : {error}" if self.automation is not None else f"Mesure refusée : {error}")
        with self._lock:
            if self.state != state or self.demand != demand:
                return False, "Le dialogue a changé pendant la mesure."
            self.offer = Offer(uuid.uuid4().hex, connection, demand, state.phase, state.retries, shape, pose, self.clock())
            self.problem = None
        return True, ""

    def _refuse(self, why: str) -> tuple[bool, str]:
        with self._lock:
            self.offer, self.problem = None, why
        return False, why

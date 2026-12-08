"""The loop of the automatic mode.

Each turn: look at the mat (source), outline and judge every piece (conformity), drop the pieces already delivered,
order the rest (queue), take the first one that is not abandoned (runner), note how it went, look again.
Positions come from fresh images; the first conformity verdict is retained while a piece is tracked.

The loop only runs while the page (or the terminal) says "marche". "Arrêter" lets the piece in progress end
(the arm goes back to rest by itself) and holds the next one.
"""

from __future__ import annotations

import time
import copy
import numpy as np
from dataclasses import dataclass
from typing import Callable

from robot_control.auto.queue import Attempts, next_piece, waiting_pieces
from robot_control.auto.state import AutoState, annotate, read_json
from robot_control.target.conformity import analyse, WORK_AREA_M
from robot_control.target.crosscheck import confirm
from robot_control.auto.delivery import delivery_measurement, pieces_in_cell
from robot_control.target.drops import cell_centres


@dataclass
class RunResult:
    success: bool
    note: str = ""
    seconds: float = 0.0
    stopped: bool = False        # the user pressed Arrêter: not a failure of the piece
    retryable: bool = False      # returned to rest after a missed grasp
    details: dict | None = None  # how the try went (ADR-002): reason, closed-gripper reading, closings, camera check


class AutoController:
    """`source`: snapshot() -> RGB top picture, empty (RGB), top_camera, base_xy, tip_xy.
    `runner`: run(piece, case) -> RunResult. `cases`: the exchange cells to fill, in turn."""

    def __init__(self, source, runner, scene: dict, state: AutoState, cases: list[str], tolerance: float | None = None, ignore_shapes=None,
                 shape_cases: dict | None = None, sleep: Callable[[float], None] = time.sleep, idle_s: float = 2.0,
                 measure_deliveries: bool = False):
        self.source, self.runner, self.scene, self.state, self.cases = source, runner, scene, state, cases
        self.tolerance, self.sleep, self.idle_s = tolerance, sleep, idle_s
        self.ignore_shapes, self.shape_cases = ignore_shapes, shape_cases
        self.live_settings = None        # callable -> the page's live settings (tries per piece)
        self.attempts = Attempts()
        self.delivered = self.trashed = self.failed = self.unconfirmed = 0
        self.case_index = 0
        self.retry_target = None
        self.retry_count = 0
        self.rejected = []               # what was seen but not taken for a piece, with the reason (shown on the page)
        self.triangle_roll = False       # bring the wrist roll to the demonstrated triangle grasp (target/grasp_roll.py)
        self.triangle_aim = 0.0          # 0: the model aims at a triangle's centre; up to 0.7: towards its tip nearest the arm
        self.crosscheck = True           # a piece seen from above must also be seen by the side camera (when the source has one)
        self._ghost_note = None
        self.measure_deliveries = measure_deliveries
        self.drop_offsets_mm = (0., 0.)
        self._triangle_note = None
        self._manual_started = time.time()
        self._manual_seen = set()
        self._manual_pending = {}
        self._verdicts = {}
        self._verdict_seq = 0
        self._demo_id, self._demo_until = None, None
        self.coordinator = None                 # optional Romo scheduler, called only at task boundaries
        self.delivery_comparison = None         # optional local experiment; never connected to Romo

    def _report_delivery(self, target, case: str) -> bool:
        """Read a new observation after the runner returns; never replace a missing measurement by the target."""
        if getattr(target, 'demo', False):
            event = dict(self.state.data.get('last_delivery') or {})
            event.update(status='demo_executed', demo=True, measurement_valid=False,
                         reason='Trajet démo exécuté ; aucune confirmation métrologique demandée.')
            self.state.record_delivery(event)
            return True
        if self.coordinator is not None and self.coordinator.delivery_pending():
            return self.coordinator.verify_delivery(target, case)
        if not self.measure_deliveries:
            return True
        try:
            _, pieces = self.look(delivery=True)
            event = delivery_measurement(pieces, case, target.shape, self.scene, camera=self.source.top_camera,
                                         operator_validated=bool(getattr(target, "manual_validation", None)))
        except Exception as error:
            event = delivery_measurement([], case, target.shape, self.scene)
            event["reason"] = f"mesure indisponible : {error}"
        if hasattr(self.source, "detect"):
            event["measurement_source"] = "simulation"
        pending = self.state.data.get('last_delivery') or {}
        if pending.get('status') == 'pending':
            event['id'] = pending['id']
            event['requested_at'] = pending['timestamp']
            for key in ('drop_offset_mm', 'commanded_target_mm'):
                if key in pending:
                    event[key] = pending[key]
        event['status'] = 'measured' if event['measurement_valid'] else 'unconfirmed'
        self.state.record_delivery(event)
        if event["measurement_valid"]:
            xy = event["measured_mm"]
            self.state.log(f"Dépose mesurée ({case}, repère ArUco 0) : X={xy['x']:.1f} mm, Y={xy['y']:.1f} mm ; "
                           f"écart au centre={event['error_mm']:.1f} mm. Précision non validée.")
            local = event['exchange_pose']
            angle = 'inconnu' if local['angle_deg'] is None else f"{local['angle_deg']:.1f}°"
            self.state.log(f"Pour Pierre (origine bas gauche de l’échange) : X={local['x_mm']:.1f} mm, "
                           f"Y={local['y_mm']:.1f} mm, angle={angle}. "
                           f"{event['orientation_reason']}.")
            return True
        self.state.log(f"Trajet compté ({case}) ; mesure caméra indisponible : {event['reason']}. Le tri continue.")
        return False

    def _cross_checked(self, pieces: list, rejected: list | None = None) -> list:
        """Drops what the side camera does not see (cables, shadows). Fails open: if it sees none of the pieces it can judge, the
        camera has probably moved or is hidden, so the check is ignored this turn and the page says so."""
        side = getattr(self.source, "side", None)
        data = side() if (self.crosscheck and side is not None and pieces) else None
        if data is None:
            return pieces
        image, empty, camera = data
        verdicts = confirm(pieces, image, empty, camera)
        judged = [v for v in verdicts if v is not None]
        if judged and not any(judged):
            note = "Paysage ne confirme aucune pièce : contrôle ignoré (caméra déplacée ou masquée ?)."
            kept = pieces
        else:
            kept = [p for p, v in zip(pieces, verdicts) if v is not False]
            for p, v in zip(pieces, verdicts):
                if v is False and rejected is not None:
                    rejected.append({"x_mm": round(p.centre_m[0] * 1000), "y_mm": round(p.centre_m[1] * 1000),
                                     "reason": f"{p.label} vu du dessus mais pas par la caméra paysage"})
            dropped = len(pieces) - len(kept)
            note = f"{dropped} pièce(s) vue(s) du dessus mais pas de côté : écartée(s) (câble, ombre ?)." if dropped else None
        if note != self._ghost_note:
            self._ghost_note = note
            if note:
                self.state.log(note)
        return kept

    def _record_attempt(self, target, case: str, attempt: int, result) -> None:
        """One line per try in essais.jsonl (ADR-002): the honest rate per try, by shape and distance, without a recording."""
        record = getattr(self.state, "record_attempt", None)
        if record is None:
            return
        base = np.asarray(getattr(self.source, "base_xy", (0.0, 0.0)), float)
        centre = np.asarray(target.centre_m, float)
        outcome = "prise" if result.success else ("arret" if result.stopped else "ratee")
        event = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "shape": getattr(target, "shape", None),
                 "conform": getattr(target, "demo_original_conform", getattr(target, "conform", None)), "case": case if target.conform else "poubelle", "attempt": attempt,
                 "x_mm": round(float(centre[0]) * 1000, 1), "y_mm": round(float(centre[1]) * 1000, 1),
                 "distance_mm": round(float(np.linalg.norm(centre - base)) * 1000), "outcome": outcome,
                 "seconds": round(float(result.seconds), 1), "note": result.note,
                 "demo": bool(getattr(target, "demo", False)),
                 "automatic_conform": getattr(target, "manual_automatic_conform", getattr(target, "demo_original_conform", target.conform)), **(result.details or {})}
        try:
            record(event)
        except (OSError, TypeError, ValueError) as error:          # the journal must never stop the cell
            self.state.log(f"Journal des essais non écrit : {error}")

    def look(self, delivery: bool = False, all_shapes: bool = False):
        snapshot = getattr(self.source, 'delivery_snapshot', self.source.snapshot) if delivery else self.source.snapshot
        image = snapshot()
        if hasattr(self.source, "detect"):              # the twin knows its pieces: no picture analysis
            return image, self.source.detect()
        kwargs = {} if self.tolerance is None else {"tolerance": self.tolerance}
        if self.ignore_shapes is not None or all_shapes:
            kwargs["ignore_shapes"] = frozenset() if all_shapes else self.ignore_shapes
        exchange = self.scene['zones']['exchange']
        exchange_bounds = (tuple(exchange['x']), tuple(exchange['y']))
        kwargs.update(bounds=None, regions=[exchange_bounds] if delivery else [WORK_AREA_M, exchange_bounds])
        rejected: list = []
        pieces = analyse(image, self.source.empty, self.source.top_camera,
                         None if delivery else self.source.base_xy, None if delivery else self.source.tip_xy, rejected=rejected, **kwargs)
        if delivery:
            return image, pieces
        pieces = self._cross_checked(pieces, rejected)
        self.rejected = rejected[:6]                    # what was seen but not taken for a piece, with the reason (page: « Écartées »)
        return image, pieces

    def _stable_conformity(self, pieces):
        """Latch the verdict, not coordinates; expire only after three absent observations."""
        result=[]
        for track in self._verdicts.values():track['missed'] += 1
        matched=set()
        for original in pieces:
            piece=original
            candidates=[(key,t) for key,t in self._verdicts.items() if key not in matched
                        and t['colour']==piece.colour
                        and np.linalg.norm(np.asarray(t['xy'])-piece.centre_m)<=.015]
            if len(candidates)==1:
                key,track=candidates[0]
                unique=sum(p.colour==track['colour'] and
                           np.linalg.norm(np.asarray(track['xy'])-p.centre_m)<=.015 for p in pieces)==1
            else:unique=False
            if not unique:
                self._verdict_seq += 1
                key=self._verdict_seq
                track={'colour':piece.colour,'conform':piece.conform,'automatic':piece.conform,
                       'reasons':list(piece.reasons),'manual':None}
                self._verdicts[key]=track
            track.update(xy=piece.centre_m,missed=0)
            matched.add(key)
            if piece.conform != track['conform'] or piece.reasons != track['reasons'] or track['manual']:
                piece=copy.copy(piece)
            piece.conform,piece.reasons=track['conform'],list(track['reasons'])
            piece.verdict_id=key
            if track['manual']:
                piece.manual_validation=track['manual']
                piece.manual_automatic_conform=track['automatic']
            result.append(piece)
        self._verdicts={k:t for k,t in self._verdicts.items() if t['missed']<3}
        return result

    def _manual_conformity(self, pieces):
        """One short-lived operator correction, matched to a unique fresh detection, never a global threshold."""
        now = time.time()
        for event in read_json(self.state.folder / 'manual-validations.json', {}).get('requests', []):
            if event['id'] not in self._manual_seen:
                self._manual_seen.add(event['id'])
                if self._manual_started <= event['created'] <= now:
                    # The most recent correction replaces an earlier decision on this same piece.
                    for key, previous in list(self._manual_pending.items()):
                        if (previous['shape'] == event['shape'] and previous['colour'] == event['colour']
                                and np.linalg.norm(np.array([previous['x_mm'], previous['y_mm']])
                                                   - [event['x_mm'], event['y_mm']]) <= 10):
                            self._manual_pending.pop(key)
                    self._manual_pending[event['id']] = event
        result = list(pieces)
        for key, event in list(self._manual_pending.items()):
            candidates = [(i, p) for i, p in enumerate(result)
                          if p.shape == event['shape'] and p.colour == event['colour']
                          and np.linalg.norm(np.asarray(p.centre_m) * 1000 - [event['x_mm'], event['y_mm']]) <= 10]
            if now - event['created'] > 30 or len(candidates) != 1:
                self._manual_pending.pop(key)
                self.state.log('Validation opérateur non appliquée : pièce déplacée, absente ou ambiguë. Validez de nouveau.')
                continue
            index, piece = candidates[0]
            piece = copy.copy(piece)
            piece.manual_automatic_conform = piece.conform
            piece.conform = event.get('operator_conform', True)
            piece.reasons = [] if piece.conform else ['non conforme : décision opérateur']
            piece.manual_validation = key
            track=self._verdicts.get(getattr(piece,'verdict_id',None))
            if track is not None:
                track.update(conform=piece.conform,reasons=list(piece.reasons),manual=key)
                piece.manual_automatic_conform=track['automatic']
                self._manual_pending.pop(key,None)
            result[index] = piece
        return result

    def queue_of(self, pieces: list) -> list:
        """The pieces still to move, numbered 1, 2, 3 in the order they will be taken (what the page draws)."""
        queue = waiting_pieces(pieces, self.scene, self.source.base_xy)
        want = self.state.wanted()
        if want == "trash":                             # trash mode: the defective pieces first
            queue.sort(key=lambda p: p.conform)
        elif want:                                      # the piece the human asked for goes first (sort is stable: nearest first)
            queue.sort(key=lambda p: not (p.shape == want and p.conform))
        for rank, piece in enumerate(queue, start=1):
            piece.number = rank
        return queue

    def publish(self, image, pieces, queue, current=None) -> None:
        abandoned = {p.number for p in pieces if self.attempts.abandoned(p.centre_m)}
        self.state.save_view(annotate(image, pieces, current.number if current else None, abandoned), image, pieces=pieces)
        observed = self.state.comparison_snapshot()
        self.state.set(queue=[{"n": p.number, "label": p.label, "conform": p.conform, "raisons": p.reasons,
                               "shape": p.shape, "colour": p.colour,
                               "observation_id": None if observed is None else observed["image_id"],
                               "manual": bool(getattr(p, "manual_validation", None)), "demo": bool(getattr(p, "demo", False)),
                               "bbox_px": [*np.asarray(p.outline_px).min(0).tolist(), *np.asarray(p.outline_px).max(0).tolist()],
                               "x_mm": round(p.centre_m[0] * 1000), "y_mm": round(p.centre_m[1] * 1000),
                               "etat": "abandonnée" if p.number in abandoned else ("en cours" if current and p.number == current.number else "attend")}
                              for p in queue],
                       current=None if current is None else current.number, rejected=getattr(self, "rejected", []),
                       delivered=self.delivered, trashed=self.trashed, failed=self.failed, unconfirmed=self.unconfirmed)

    def _demo_mode(self) -> bool:
        command = self.state.demo_request()
        if command is None:
            self.state.set(demo={'active': False})
            return False
        if self.coordinator is not None and self.coordinator.link.on:
            self.state.set_run(False)
            self.state.set(demo={'active': False})
            self.state.log('Démo arrêtée : éteignez Romo pour utiliser la démo locale.')
            return False
        now = time.monotonic()
        if command['id'] != self._demo_id:
            self._demo_id = command['id']
            self._demo_until = now + command['seconds'] if command['seconds'] else None
            self.retry_target, self.retry_count = None, 0
            self.state.log('Démo démarrée : tri Auto continu, cases habituelles et non-conformes à la poubelle.')
        if self._demo_until is not None and now >= self._demo_until:
            self.state.set_run(False)
            self.state.set(demo={'active': False})
            self.state.log('Démo terminée : durée écoulée, dernière pièce terminée et bras au repos.')
            return False
        self.state.set(demo={'active': True, 'remaining_s': None if self._demo_until is None else
                             max(0, round(self._demo_until - now)), 'seconds': command['seconds'], 'ends_at': None if self._demo_until is None else
                             time.time() + max(0, self._demo_until - now)})
        return True

    def turn(self) -> str:
        """One decision. Returns "idle" (nothing to take), "ran" or "stopped"."""
        demo = self._demo_mode()
        if self.state.take_stats_reset():
            self.delivered, self.trashed, self.failed, self.unconfirmed = 0, 0, 0, 0
            self.state.set(delivered=0, trashed=0, failed=0, unconfirmed=0)
            self.state.log("Compteurs remis à zéro : déposées, jetées et échecs.")
        if self.state.take_clear():                         # « Effacer le journal » on the page: set-aside pieces are tried again
            self.attempts = Attempts(self.attempts.maximum)
            self.retry_target, self.retry_count = None, 0
            self.state.clear_log()
            self.state.log("Journal effacé : les pièces mises de côté sont de nouveau à prendre.")
        if self.live_settings is not None:                  # tries per piece, size tolerance and cells follow the page
            try:
                live = self.live_settings()
                self.attempts.maximum = int(live["max_attempts"])
                self.tolerance = float(live["tolerance"])
                self.shape_cases = dict(live["cases"])
                self.crosscheck = bool(live.get("crosscheck", True))
                if "stars" in live:                         # Handle stars on the page
                    self.ignore_shapes = frozenset() if live["stars"] else frozenset({"star"})
                self.triangle_aim = float(live.get("triangle_aim", 0.0))
                self.triangle_roll = bool(live.get("triangle_roll", False))
                self.drop_offsets_mm = (float(live.get('drop_dx_mm', 0.)), float(live.get('drop_dy_mm', 0.)))
            except (KeyError, TypeError, ValueError):
                pass
        triangle_note = (self.triangle_aim, self.triangle_roll)
        if triangle_note != self._triangle_note:
            self._triangle_note = triangle_note
            self.state.log(f"Triangle : visée {'au centre' if not self.triangle_aim else 'vers la pointe (' + str(self.triangle_aim) + ')'} ; "
                           f"correction du poignet {'activée (expérimentale)' if self.triangle_roll else 'désactivée (modèle seul)' }.")
        if self.coordinator is not None and self.coordinator.awaiting():
            # The deposited piece is measured by Romo's own path. Do not detect feed pieces again.
            self.coordinator.select([])
            image = self.source.snapshot()
            self.state.save_view(image, image)
            self.state.set(status="en attente", current=None, queue=[],
                           delivered=self.delivered, trashed=self.trashed, failed=self.failed, unconfirmed=self.unconfirmed)
            return "stopped"
        image, pieces = self.look()
        pieces = self._manual_conformity(self._stable_conformity(pieces))
        queue_pieces = pieces
        if demo:
            queue_pieces = [copy.copy(p) for p in pieces]
            for candidate in queue_pieces:
                candidate.demo = True
        queue = self.queue_of(queue_pieces)
        target = next_piece(queue, self.attempts)
        running = self.state.wants_to_run()
        want = self.state.wanted()
        if self.coordinator is not None:
            selection = self.coordinator.select(queue)
            if selection is not None:
                running, want = selection
        if want == "trash":                                 # trash mode: the defective pieces, one after the other
            target = next((p for p in queue if not p.conform and not self.attempts.abandoned(p.centre_m)), None)
            if target is None:
                self.publish(image, queue, queue)
                self.state.set_run(False)
                self.state.set(status="en attente", message="Plus de pièce non conforme à jeter.")
                return "idle"
        elif want:                                          # the human chose a shape: only a conform piece of it
            target = next((p for p in queue if p.shape == want and p.conform and not self.attempts.abandoned(p.centre_m)), None)
            if target is None:
                self.publish(image, queue, queue)
                self.state.set_run(False)
                self.state.set(status="en attente", message=f"Aucune pièce conforme de forme « {want} » sur le tapis.")
                return "idle"
        if running and self.retry_target is not None:
            previous = self.retry_target
            candidates = [p for p in queue if (p.shape, p.colour, p.conform) ==
                          (previous.shape, previous.colour, previous.conform)
                          and np.linalg.norm(np.asarray(p.centre_m) - previous.centre_m) <= .06]
            if len(candidates) != 1 and demo:
                self.retry_target, self.retry_count = None, 0
                self.state.log('Démo : reprise ambiguë, nouvelle sélection au prochain tour.')
                return "idle"
            if len(candidates) != 1:
                self.state.set_run(False)
                self.state.set(status="arrêté", message="Reprise interrompue : pièce introuvable ou ambiguë. Vérifiez le tapis avant de relancer.")
                self.state.log("Aucune reprise aux anciennes coordonnées : pièce introuvable ou ambiguë.")
                self.retry_target, self.retry_count = None, 0
                self.publish(image, queue, queue)
                return "stopped"
            target = candidates[0]
            self.state.log(f"Pièce recherchée à nouveau : cible recalculée à {target.centre_m[0]*1000:.0f}, {target.centre_m[1]*1000:.0f} mm.")
        self.publish(image, queue, queue, target if running else None)
        if target is None:
            waiting = len(queue)
            self.state.set(status="en attente", message="Démo en attente de nouvelles pièces reconnues." if demo else "Aucune pièce à prendre." if not waiting
                           else f"{waiting} pièce(s) abandonnée(s) après {self.attempts.maximum} échecs.")
            return "idle"
        if not running:
            self.state.set(status="arrêté")
            return "stopped"
        case = (self.shape_cases or {}).get(target.shape) or self.cases[self.case_index % len(self.cases)]
        if demo and target.conform and pieces_in_cell(pieces, self.scene, case):
            self.state.set(status="en attente", message=f"Démo : {case} occupée. Pause pour libérer la case de cette forme.")
            return "idle"
        where = "poubelle" if not target.conform else case
        if target.conform and not demo and self.measure_deliveries and pieces_in_cell(pieces, self.scene, case):
            if self.coordinator is not None:
                self.coordinator.fault(f"{case} occupée : la pièce demandée ne peut pas être posée.")
            self.state.set_run(False)
            self.state.set(status="arrêté")
            self.state.log(f"{case} occupée : aucune nouvelle dépose. Retirez la pièce avant de relancer.")
            return "stopped"
        self.state.set(status="marche")
        target.drop_offsets_mm = self.drop_offsets_mm
        target.triangle_settings = (self.triangle_aim, self.triangle_roll)
        if self.measure_deliveries:
            pending = None
            if target.conform:
                pending = delivery_measurement([], case, target.shape, self.scene)
                pending.update(status='pending', reason='dépose pas encore effectuée')
                dx, dy = self.drop_offsets_mm
                pending.update(drop_offset_mm={'x':dx,'y':dy}, commanded_target_mm={
                    'x':round(pending['target_mm']['x']+dx,1), 'y':round(pending['target_mm']['y']+dy,1)})
            self.state.set(last_delivery=pending)
        self.state.log(f"Pièce {target.number} ({target.label}) : {'conforme' if target.conform else 'NON conforme (' + ', '.join(target.reasons) + ')'} → {where}")
        self.state.log(f"Prise détectée (repère ArUco 0) : X={target.centre_m[0]*1000:.1f} mm, Y={target.centre_m[1]*1000:.1f} mm.")
        if target.conform:
            centre = cell_centres(self.scene['zones']['exchange'], 2, 2)[case]
            self.state.log(f"Centre visé ({case}, théorique) : X={centre[0]*1000:.1f} mm, Y={centre[1]*1000:.1f} mm.")
            dx, dy = self.drop_offsets_mm
            self.state.log(f"Correction de dépose : X{dx:+g} mm / Y{dy:+g} mm ; cible de pince "
                           f"X={centre[0]*1000+dx:.1f}, Y={centre[1]*1000+dy:.1f} mm (figée pour cette pièce).")
        target.grasp_xy = None
        target.roll_base = None
        if target.shape == "triangle" and self.triangle_roll and getattr(target, "orientation_deg", None) is not None:
            from robot_control.target.grasp_roll import azimuth_deg, roll_base

            target.roll_base = roll_base(target.orientation_deg, azimuth_deg(target.centre_m, self.source.base_xy))
            self.state.log(f"Roulis du poignet ramené à la prise démontrée (triangle à {target.orientation_deg:.0f} degrés).")
        if target.shape == "triangle" and self.triangle_aim > 0:
            if getattr(target, "tip_xy", None) is None:
                self.state.log("Pointe principale du triangle pas assez nette : visée au centre.")
            else:
                centre, tip = np.asarray(target.centre_m, float), np.asarray(target.tip_xy, float)
                target.grasp_xy = tuple(float(v) for v in centre + self.triangle_aim * (tip - centre))
                self.state.log(f"Visée du triangle : {self.triangle_aim:g} du centre vers la pointe principale.")
        attempt = self.retry_count + 1 if self.retry_target is not None else 1
        manual = getattr(target, 'manual_validation', None)
        if manual:
            for key, event in list(self._manual_pending.items()):
                if (event['shape'], event['colour']) == (target.shape, target.colour) and np.linalg.norm(
                        np.asarray(target.centre_m) * 1000 - [event['x_mm'], event['y_mm']]) <= 10:
                    self._manual_pending.pop(key)
            verdict = 'conforme' if target.conform else 'non conforme'
            self.state.log(f'{target.label} : {verdict} selon l’opérateur pour cette prise ; critères automatiques inchangés.')
        result = self.runner.run(target, case)
        self._record_attempt(target, case, attempt, result)
        if result.success:
            self._verdicts.pop(getattr(target,'verdict_id',None),None)
            self.retry_target, self.retry_count = None, 0
            # Count the completed route once, independently of camera metrology.
            if target.conform:
                self.delivered += 1
                self.case_index += 1
            else:
                self.trashed += 1
            self.state.set(delivered=self.delivered, trashed=self.trashed)
            if target.conform and self.delivery_comparison is not None:
                # Pause before observing: the next piece must never move during the comparison.
                self.state.set_run(False)
                try:
                    self.delivery_comparison(target, case)
                except Exception as error:
                    self.state.log(f"Comparatif caméra interrompu : {error}. Essai à vérifier ; aucune mesure envoyée.")
                self.state.set_run(False)
                self.state.set(status="arrêté", message="Comparatif terminé. Retirez la pièce déposée avant de relancer.")
                return "ran"
            if target.conform and not self._report_delivery(target, case):
                if self.coordinator is None or not self.coordinator.awaiting():
                    self.unconfirmed += 1
                    self.state.set(unconfirmed=self.unconfirmed)
                if self.coordinator is not None:
                    self.coordinator.completed(target, result, False)
                return "ran"
            self.state.log(f"Pièce {target.number} : fait en {result.seconds:.0f} s. {result.note}".strip())
        elif result.stopped:
            if self.measure_deliveries and self.state.data.get('last_delivery'):
                event = {**self.state.data['last_delivery'], 'status': 'stopped', 'reason': result.note}
                self.state.record_delivery(event)
            self.retry_target, self.retry_count = None, 0
            self.state.set_run(False)
            self.state.set(status="arrêté")
            self.state.log(f"Pièce {target.number} : {result.note}.")
        else:
            if self.measure_deliveries and self.state.data.get('last_delivery'):
                event = {**self.state.data['last_delivery'], 'status': 'failed', 'reason': result.note}
                self.state.record_delivery(event)
            self.failed += 1
            self.attempts.failed(target.centre_m)
            self.state.log(f"Pièce {target.number} : échec ({result.note}).")
            if result.retryable:
                self.retry_count += 1
                if self.retry_count >= self.attempts.maximum:
                    if not demo:
                        self.state.set_run(False)
                        self.state.set(status="arrêté", message="Deux prises manquées : vérifiez la pièce et les caméras avant de relancer.")
                    else:
                        self.state.set(status="en attente", message="Démo : limite d’essais atteinte pour cette pièce, passage aux autres.")
                    self.retry_target, self.retry_count = None, 0
                else:
                    self.retry_target = target
                    self.state.log("Bras au repos : nouvelle observation avant la seconde tentative.")
        if want and want != "trash" and self.retry_target is None:      # one piece per request (the trash mode goes on until none is left)
            self.state.set_run(False)
            self.state.set(status="arrêté")
        if self.coordinator is not None:
            self.coordinator.completed(target, result)
        return "ran"

    def run(self, max_turns: int | None = None, stop_when_empty: bool = False) -> None:
        turns = 0
        while max_turns is None or turns < max_turns:
            outcome = self.turn()
            turns += 1
            if outcome == "idle" and stop_when_empty:
                return
            if outcome != "ran":
                pending = self.coordinator is not None and self.coordinator.awaiting()
                self.sleep(min(self.idle_s, 0.1) if pending else self.idle_s)

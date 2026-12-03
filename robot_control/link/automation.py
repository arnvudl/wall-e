"""Schedule Romo work at controller boundaries; never interrupt a piece to serve a new request.

Coordinates are never sent by themselves: once the piece is placed (or Romo did not detect it), the arm is locked, the
piece is measured and the page shows "Envoyer X · Y · angle". Only the human's click sends FORME_PRESENTE.
"""

import time

from robot_control.link.protocol import Phase, SHAPES


class RomoAutomation:
    def __init__(self, link, controller, state):
        self.link, self.controller, self.state = link, controller, state
        link.automation = self
        self._selection = None
        self._correction = None
        self._handed = None                 # (connection, demand) whose piece is placed: waiting for the human's send
        self._faulted = False
        self._connection = getattr(link, 'connection_id', '')

    def select(self, pieces):
        """Called only between runs, after a fresh observation. None means ordinary manual cell operation."""
        link = self.link
        if not link.on:
            self._selection, self._correction, self._handed = None, None, None
            self._faulted = False
            return None
        connection = getattr(link, 'connection_id', '')
        if connection != self._connection:
            self._connection = connection
            self._selection, self._correction, self._handed, self._faulted = None, None, None, False
        if self._faulted:
            self.state.set_run(False)
            return False, None
        state = link.state
        if not link.connected or state is None:
            self.state.set_run(False)
            return False, None
        phase = state.phase
        if self.awaiting():                 # piece placed or Romo's correction: the arm stays still until the human sends
            link.bridge.motion_locked.set()
            if phase is Phase.CORRECTION:
                key = (connection, link.demand, state.retries)
                if self._correction != key:
                    self._correction = key
                    self._offer()
            self.state.set_run(False)
            return False, None
        want = 'trash' if phase is Phase.LIBRE else SHAPES.get(state.shape) if phase is Phase.DEPOSE else None
        if want != self._selection:
            self.controller.retry_target, self.controller.retry_count = None, 0
            self._selection = want
        if phase is Phase.DEMANDEE and link.bridge.arm_at_rest:
            available = any(p.conform and p.shape == SHAPES[state.shape]
                            and not self.controller.attempts.abandoned(p.centre_m) for p in pieces)
            link._send('dispo' if available else 'absente', phase)
        running = phase in (Phase.LIBRE, Phase.DEPOSE)
        if phase is Phase.DEPOSE and not any(p.conform and p.shape == want
                                             and not self.controller.attempts.abandoned(p.centre_m) for p in pieces):
            self.fault('La pièce réservée est introuvable : aucune prise aux anciennes coordonnées.')
            running = False
        self.state.set_run(running)
        return running, want

    def awaiting(self):
        """True while coordinates wait for the human's send: our piece is placed, or Romo asked for a correction."""
        link = self.link
        state = link.state
        if not link.on or self._faulted or state is None:
            return False
        if state.phase is Phase.CORRECTION:
            return True
        return state.phase is Phase.DEPOSE and self._handed == (getattr(link, 'connection_id', ''), link.demand)

    def fault(self, why):
        self._faulted = True
        self.link.bridge.motion_locked.set()
        self.state.set_run(False)
        self.link.log(f'Romo automatique : {why}')
        state = self.link.state
        if self.link.on and state is not None and state.phase not in (Phase.DEFAUT, Phase.ARRET):
            self.link._send('defaut', state.phase)

    def completed(self, piece, result, delivery_ok=True):
        link = self.link
        if not link.on:
            return
        state = link.state
        if result.stopped:
            self.fault('Essai arrêté : vérifier la zone avant de reprendre.')
        elif piece.conform and state is not None and state.phase is Phase.DEPOSE:
            if not result.success and delivery_ok and self.controller.retry_target is not None:
                self.link.log('Romo automatique : prise manquée, nouvelle tentative avant toute annonce.')
            elif not result.success or not delivery_ok:
                self.fault('Prise ou dépose non confirmée : aucune pièce annoncée à Romo.')
            else:
                self._handed = (getattr(link, 'connection_id', ''), link.demand)
                link.bridge.motion_locked.set()
                self.state.set_run(False)
                self._offer()

    def _offer(self):
        """Measure the piece with the arm at rest and show the coordinates on the page. Nothing is sent: a refused
        measure only leaves the "Mesurer" button."""
        link = self.link
        deadline = time.monotonic() + 2.0
        while not link.bridge.arm_at_rest and time.monotonic() < deadline:
            time.sleep(.02)
        done, why = link.measure_offer()
        link.log('Romo : coordonnées prêtes, vérifiez puis cliquez sur Envoyer.' if done
                 else f'Romo : {why} Cliquez sur Mesurer quand la pièce est nette.')

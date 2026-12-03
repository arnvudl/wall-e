"""Schedule Romo work at controller boundaries; never interrupt a piece to serve a new request."""

import time

from robot_control.link.panel import _same
from robot_control.link.protocol import Phase, SHAPES, valid_pose


class RomoAutomation:
    def __init__(self, link, controller, state):
        self.link, self.controller, self.state = link, controller, state
        link.automation = self
        self._selection = None
        self._correction = None
        self._faulted = False
        self._connection = getattr(link, 'connection_id', '')

    def select(self, pieces):
        """Called only between runs, after a fresh observation. None means ordinary manual cell operation."""
        link = self.link
        if not link.on:
            self._selection, self._correction = None, None
            self._faulted = False
            return None
        connection = getattr(link, 'connection_id', '')
        if connection != self._connection:
            self._connection = connection
            self._selection, self._correction, self._faulted = None, None, False
        if self._faulted:
            self.state.set_run(False)
            return False, None
        state = link.state
        if not link.connected or state is None:
            self.state.set_run(False)
            return False, None
        phase = state.phase
        want = 'trash' if phase is Phase.LIBRE else SHAPES.get(state.shape) if phase is Phase.DEPOSE else None
        if want != self._selection:
            self.controller.retry_target, self.controller.retry_count = None, 0
            self._selection = want
        if phase is Phase.DEMANDEE and link.bridge.arm_at_rest:
            available = any(p.conform and p.shape == SHAPES[state.shape]
                            and not self.controller.attempts.abandoned(p.centre_m) for p in pieces)
            link._send('dispo' if available else 'absente', phase)
        elif phase is Phase.CORRECTION:
            key = (getattr(link, 'connection_id', ''), link.demand, state.retries)
            if self._correction != key:
                self._correction = key
                self._announce(state, link.demand)
        running = phase in (Phase.LIBRE, Phase.DEPOSE)
        if phase is Phase.DEPOSE and not any(p.conform and p.shape == want
                                             and not self.controller.attempts.abandoned(p.centre_m) for p in pieces):
            self.fault('La pièce réservée est introuvable : aucune prise aux anciennes coordonnées.')
            running = False
        self.state.set_run(running)
        return running, want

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
            if not result.success or not delivery_ok:
                self.fault('Prise ou dépose non confirmée : aucune pièce annoncée à Romo.')
            else:
                self._announce(state, link.demand)

    def _announce(self, expected, demand):
        """Two fresh camera measures, measured rest, and unchanged dialogue before any handover."""
        link = self.link
        deadline = time.monotonic() + 2.0
        while not link.bridge.arm_at_rest and time.monotonic() < deadline:
            time.sleep(.02)
        try:
            if not link.bridge.arm_at_rest:
                raise ValueError('bras pas au repos mesuré')
            first = link._measured(expected.shape, link.bridge.frame_count)
            again = link._measured(expected.shape, link.bridge.frame_count)
            if not valid_pose(first) or not valid_pose(again) or not _same(expected.shape, first, again):
                raise ValueError('position absente ou pièce déplacée entre les mesures')
            if (not link.on or not link.connected or link.state != expected or link.demand != demand
                    or not link.bridge.arm_at_rest):
                raise ValueError('dialogue ou position du bras changé pendant la mesure')
        except Exception as error:
            self.fault(f'Mesure refusée : {error}')
            return
        word = 'posee' if expected.phase is Phase.DEPOSE else 'corrigee'
        link._send(' '.join([word, *map(str, again)]), expected.phase)

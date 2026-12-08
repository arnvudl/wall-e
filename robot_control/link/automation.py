"""Schedule Romo work at controller boundaries; never interrupt a piece to serve a new request.

After deposit, keep the arm locked, wait for measured rest and settling, then retry fresh camera
measurements every two seconds and send automatically once the result is stable.
"""

import time

from robot_control.link.protocol import Phase, SHAPES


class RomoAutomation:
    def __init__(self, link, controller, state, *, parallel_trash=False):
        self.link, self.controller, self.state = link, controller, state
        self.parallel_trash = parallel_trash
        link.automation = self
        self._delivery_started = None
        self._selection = None
        self._handed = None                 # (connection, demand) whose piece is placed: automatic measure/send pending
        self._faulted = False
        self._connection = getattr(link, 'connection_id', '')
        self._next_measure = 0.0
        self._rest_since = None
        self._pending_case = None
        self._sent = None
        self._missing_since = None
        self._absent = None                 # (reason, since): FORME_ABSENTE owed to Pierre once the arm is measured at rest

    def parallel_trash_allowed(self, state):
        """Opt-in only after Pierre has received ZONE_OK; never enter the exchange square."""
        return self.parallel_trash and state.phase is Phase.ROMO_EN_ZONE

    def select(self, pieces):
        """Called only between runs, after a fresh observation. None means ordinary manual cell operation."""
        link = self.link
        if not link.on:
            self._selection, self._handed = None, None
            self._faulted = False
            self._pending_case, self._sent, self._rest_since = None, None, None
            self._missing_since, self._absent = None, None
            return None
        connection = getattr(link, 'connection_id', '')
        if connection != self._connection:
            self._connection = connection
            self._selection, self._handed, self._faulted = None, None, False
            self._pending_case, self._sent, self._rest_since = None, None, None
            self._missing_since, self._absent = None, None
            self._next_measure = 0.0
        if self._faulted:
            self.state.set_run(False)
            return False, None
        state = link.state
        if not link.connected or state is None:
            self.state.set_run(False)
            return False, None
        phase = state.phase
        if self._absent is not None:
            self._unavailable(self._absent[0])
            return False, None
        if self.awaiting():
            link.bridge.motion_locked.set()
            self.state.set_run(False)
            self._offer()
            return False, None
        want = 'trash' if phase is Phase.LIBRE or self.parallel_trash_allowed(state) else SHAPES.get(state.shape) if phase is Phase.DEPOSE else None
        if want != self._selection:
            self.controller.retry_target, self.controller.retry_count = None, 0
            self._selection = want
        if phase is Phase.DEMANDEE and link.bridge.arm_at_rest:
            available = any(p.conform and p.shape == SHAPES[state.shape]
                            and not self.controller.attempts.abandoned(p.centre_m) for p in pieces)
            link._send('dispo' if available else 'absente', phase)
        running = phase in (Phase.LIBRE, Phase.DEPOSE) or self.parallel_trash_allowed(state)
        if phase is Phase.DEPOSE:
            available = any(p.conform and p.shape == want
                            and not self.controller.attempts.abandoned(p.centre_m) for p in pieces)
            if not available:
                running = False
                link.bridge.motion_locked.set()
                if self._missing_since is None:
                    self._missing_since = time.monotonic()
                    link.log(f'Romo : {state.shape} non retrouvé conforme sur cette image. '
                             'Le bras attend ; nouvelles observations pendant 6 secondes, sans utiliser les anciennes coordonnées.')
                elif time.monotonic() - self._missing_since >= 6.0:
                    self._unavailable('Pièce toujours absente, non conforme ou déjà écartée après les échecs.')
            else:
                self._missing_since = None
                link.bridge.motion_locked.clear()
        else:
            self._missing_since = None
        self.state.set_run(running)
        return running, want

    def awaiting(self):
        """True while our deposited piece awaits automatic coordinates or Romo requested a correction."""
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
            elif not result.success and delivery_ok and getattr(result, 'retryable', False):
                self._unavailable('Nombre maximal de prises atteint, la pince n’a pas confirmé la pièce.')
            elif not result.success:
                self.fault('Prise ou dépose non confirmée : aucune pièce annoncée à Romo.')
            else:
                if not self.awaiting():
                    self._begin_delivery()

    def _unavailable(self, reason):
        link = self.link
        self.state.set_run(False)
        link.bridge.motion_locked.set()
        if not link.bridge.arm_at_rest:
            # The control loop marks the rest one tick after the result: wait a little, never move meanwhile.
            if self._absent is None:
                self._absent = (reason, time.monotonic())
                link.log('Romo : prise abandonnée, attente du repos mesuré avant de prévenir Pierre (FORME_ABSENTE).')
            elif time.monotonic() - self._absent[1] >= 5.0:
                self._absent = None
                self.fault('Retour du bras au repos non confirmé : impossible de terminer la demande.')
            return
        self._absent = None
        link.log(f'Romo : {reason} FORME_ABSENTE envoyé à Pierre ; attente de sa prochaine demande, sans redémarrage.')
        done, why = link._send('prise_ratee', link.state.phase)
        if not done:
            self.fault(f'Impossible de prévenir Pierre : {why}')
        self.controller.retry_target, self.controller.retry_count = None, 0

    def delivery_pending(self):
        link = self.link
        return bool(link.on and link.connected and not self._faulted and link.state is not None
                    and link.state.phase is Phase.DEPOSE)

    def verify_delivery(self, piece, case):
        """Use the whole Romo square, not the historical quarter-cell acceptance gate."""
        self._pending_case = case
        self._begin_delivery()
        return False

    def _begin_delivery(self):
        self._delivery_started = time.monotonic()
        link = self.link
        self._handed = (getattr(link, 'connection_id', ''), link.demand)
        self._rest_since = time.monotonic() if link.bridge.arm_at_rest else None
        self._next_measure = 0.0
        self._sent = None
        link.bridge.motion_locked.set()
        self.state.set_run(False)
        link.log('Romo : dépose terminée, attente du repos et de 1 seconde de stabilisation. '
                 'Mesure du carré complet puis envoi automatiques ; aucun clic nécessaire.')

    def _offer(self):
        link = self.link
        state = link.state
        if not self.awaiting():
            return
        token = (getattr(link, 'connection_id', ''), link.demand, state.phase, state.retries)
        if token == self._sent:
            return
        if not link.bridge.arm_at_rest:
            self._rest_since = None
            return
        now = time.monotonic()
        if self._rest_since is None:
            self._rest_since = now
        if now - self._rest_since < 1.0 or now < self._next_measure:
            return
        link.log('Romo : mesure automatique sur images fraîches, bras au repos verrouillé.')
        try:
            done, why = link.measure_offer()
            if done:
                done, why = link.confirm_offer()
        except Exception as error:
            done, why = False, str(error)
        self._next_measure = time.monotonic() + 2.0
        if done:
            self._sent = token
            if self._pending_case is not None:
                self._pending_case = None
            elapsed = '' if self._delivery_started is None else f' ({time.monotonic()-self._delivery_started:.2f} s après la fin de dépose)'
            link.log(f'Romo : FORME_PRESENTE envoyée{elapsed}. Mesures arrêtées ; attente de réservation de Pierre.')
        else:
            link.log(f'Romo : mesure en attente ({why}). Nouvelle tentative dans 2 secondes, '
                     'sans reprendre de pièce et sans abandon pour ce refus caméra.')

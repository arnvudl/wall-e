"""Validated live requests, separate acknowledgements and an append-only settings journal."""

from __future__ import annotations

import copy
import json
import math
import threading
import time
import uuid
from pathlib import Path

from robot_control.auto.cells import CASES, SHAPE_CASES, SHAPES
from robot_control.auto.noise import NoiseProfile
from robot_control.target.finish import DEFAULT_FINISH_MODE
from robot_control.auto.state import read_json, write_json

BASE_FIELDS = {'noise_scale', 'near_noise_scale', 'num_steps', 'inference'}
# Live settings added later: arm speed (1 = the demonstrations' speed), steps played before asking again, async trigger.
# trash_speed / exchange_speed: the recorded drop paths (and the return to rest), slower than the demonstrations by default;
# max_attempts: tries on a piece before it is set aside.
EXTRA_DEFAULTS = {'speed': 1.0, 'horizon': 50, 'threshold': 0.7, 'trash_speed': 0.7, 'exchange_speed': 0.6, 'max_attempts': 2,
                  'grasp_timeout': 30.0, 'tolerance': 0.2, 'cases': SHAPE_CASES,
                  'erase': True, 'gripper_speed': 1.0, 'gripper_force': 100, 'crosscheck': True,
                  'carry_lift': 3.0, 'triangle_aim': 0.0, 'stars': True, 'triangle_roll': False,
                  'drop_dx_mm': 0.0, 'drop_dy_mm': 0.0, 'grasp_lower': 0.0, 'dive_from_mm': 200.0, 'dive_per_100mm': 0.0,
                  'one_grip': True, 'retreat_lift': 6.0, 'grasp_check': True, 'stiff_arm': False, 'close_s': 0.2, 'finish': DEFAULT_FINISH_MODE}
# finish (v4, target/finish.py): "off" = the model to the end of the grasp; "serrage" = when the model starts to close, the arm
# is held and the gripper closed firmly; "geometrie" = first the posture of translator v3 (beyond 200 mm), then the firm grip.
# ADR-002. one_grip: one closing of the gripper per try (a reopening with nothing held ends the try: no second grasp on the spot).
# retreat_lift: cm the gripper rises straight up after a miss or a stop before folding back (0 = straight to rest, as before).
# grasp_check: during the drop the top camera checks that the piece has left its place (else: the try is a miss).
# stiff_arm: P 48 instead of 16 on shoulder_lift and elbow_flex, set when the arm connects: next launch only.
# grasp_lower: mm; the target posture given to the model is lowered by this much (0 = as the translator gives it).
# dive_from_mm / dive_per_100mm: beyond dive_from_mm from the arm's base, the piece is aimed dive_per_100mm mm lower per 100 mm
# (added to grasp_lower, at most 30 mm in all; target/drops.py dive_mm). A slope of 0 changes nothing.
# triangle_roll: the wrist roll is brought to the demonstrated one (jaws along a tip and the opposite edge): see target/grasp_roll.py.
# stars: False leaves the green stars on the mat (a quick way out when a shadow is taken for a star).
# carry_lift: cm the drop path is carried higher between grasp and release. triangle_aim: 0 = aim at the triangle's centre, 1 = at a tip.
# crosscheck: a piece found from above must also be seen by the side camera (paysage); green cannot be checked and is kept.
# erase: hide the other pieces from the model, as in training (False: it sees every piece, to compare).
# gripper_speed: 1 = the model's own gripper orders; below 1 the gripper's target moves at most this fraction of 6 units a tick.
# gripper_force: % of the torque limit LeRobot sets (500/1000): never above 100, so never stronger than LeRobot's own limit.
FIELDS = BASE_FIELDS | set(EXTRA_DEFAULTS)
PIECE_FIELDS = {'inference', 'drop_dx_mm', 'drop_dy_mm', 'triangle_aim', 'triangle_roll'}
_request_lock = threading.Lock()


def validate_settings(value, supports_target=True) -> dict:
    if not isinstance(value, dict) or not BASE_FIELDS <= set(value) <= FIELDS:
        raise ValueError('Envoyez uniquement le hasard, le profil proche, les étapes de calcul, le mode, la vitesse, les pas joués et le seuil.')
    value = {**EXTRA_DEFAULTS, **value}
    noise, near = value['noise_scale'], value['near_noise_scale']
    for number in [noise] + ([] if near is None else [near]):
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ValueError('Les facteurs de hasard doivent être des nombres finis entre 0 et 1.')
    NoiseProfile(noise, near)
    if near is not None and not supports_target:
        raise ValueError('Ce modèle ne fournit pas les quatre angles cibles du mode progressif.')
    steps = value['num_steps']
    if type(steps) is not int or steps not in (5, 10, 20, 30):
        raise ValueError('Choisissez 5, 10, 20 ou 30 étapes de calcul.')
    if value['inference'] not in ('sync', 'async'):
        raise ValueError('Choisissez le mode synchrone ou asynchrone.')
    speed, horizon, threshold = value['speed'], value['horizon'], value['threshold']
    for number in (speed, threshold):
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ValueError('La vitesse et le seuil doivent être des nombres finis.')
    if not 0.4 <= speed <= 1.0:          # never tried above the demonstrations' speed: not offered
        raise ValueError('La vitesse doit être comprise entre 0,4 et 1.')
    if type(horizon) is not int or not 10 <= horizon <= 50:
        raise ValueError('Les pas joués doivent être un entier entre 10 et 50.')
    if not 0.5 <= threshold <= 0.9:
        raise ValueError('Le seuil de redemande doit être compris entre 0,5 et 0,9.')
    for key in ('trash_speed', 'exchange_speed'):
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not 0.3 <= number <= 1.0:
            raise ValueError('Les vitesses de dépose doivent être comprises entre 0,3 et 1.')
    if type(value['max_attempts']) is not int or not 1 <= value['max_attempts'] <= 10:
        raise ValueError('Les essais par pièce doivent être un entier entre 1 et 10.')
    for key, low, high, label in (('grasp_timeout', 10, 90, 'Le délai de prise'), ('tolerance', 0.05, 0.4, 'La tolérance de taille')):
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f'{label} doit être compris entre {low} et {high}.')
    if any(type(value[key]) is not bool for key in ('erase', 'crosscheck', 'stars', 'triangle_roll', 'one_grip', 'grasp_check', 'stiff_arm')):
        raise ValueError('Effacer les autres pièces, Cross-check, Étoiles, Une fermeture, Vérif caméra et Bras raide : oui ou non.')
    if value['finish'] not in ('off', 'serrage', 'geometrie'):
        raise ValueError('Fin de prise : off, serrage ou geometrie.')
    number = value['close_s']
    if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not 0.2 <= number <= 3.0:
        raise ValueError('Le temps de fermeture doit être compris entre 0,2 et 3 s.')
    number = value['retreat_lift']
    if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not 0.0 <= number <= 8.0:
        raise ValueError('La montée de retrait doit être comprise entre 0 et 8 cm.')
    for key, low, high, label in (('grasp_lower', 0.0, 30.0, 'La descente de la cible'), ('dive_from_mm', 100.0, 400.0, 'La distance de début de plongée'),
                                  ('dive_per_100mm', 0.0, 15.0, 'La plongée par 100 mm'),('carry_lift', 0.0, 6.0, 'La hauteur de transport'), ('triangle_aim', 0.0, 1.0, 'La visée du triangle')):
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f'{label} doit être comprise entre {low} et {high}.')
    for key in ('drop_dx_mm', 'drop_dy_mm'):
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not -10 <= number <= 10:
            raise ValueError('Les décalages de dépose doivent être compris entre -10 et +10 mm.')
    gripper_speed, gripper_force = value['gripper_speed'], value['gripper_force']
    for number, low, high, label in ((gripper_speed, 0.2, 1.0, 'La vitesse de la pince'), (gripper_force, 20, 100, 'La force de la pince')):
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f'{label} doit être comprise entre {low} et {high}.')
    cases = value['cases']
    if not isinstance(cases, dict) or set(cases) != set(SHAPES) or any(c not in CASES for c in cases.values()):
        raise ValueError('Donnez une case valide (1-1, 1-2, 2-1 ou 2-2) pour chacune des quatre formes.')
    return {'noise_scale': float(noise), 'near_noise_scale': None if near is None else float(near),
            'num_steps': steps, 'inference': value['inference'], 'speed': float(speed), 'horizon': horizon,
            'threshold': float(threshold), 'trash_speed': float(value['trash_speed']),
            'exchange_speed': float(value['exchange_speed']), 'max_attempts': value['max_attempts'],
            'grasp_timeout': float(value['grasp_timeout']), 'tolerance': float(value['tolerance']), 'cases': dict(cases),
            'erase': value['erase'], 'crosscheck': value['crosscheck'], 'stars': value['stars'], 'triangle_roll': value['triangle_roll'], 'carry_lift': float(value['carry_lift']), 'grasp_lower': float(value['grasp_lower']),
            'dive_from_mm': float(value['dive_from_mm']), 'dive_per_100mm': float(value['dive_per_100mm']),'triangle_aim': float(value['triangle_aim']), 'gripper_speed': float(gripper_speed), 'gripper_force': float(gripper_force),
            'drop_dx_mm': float(value['drop_dx_mm']), 'drop_dy_mm': float(value['drop_dy_mm']),
            'one_grip': value['one_grip'], 'retreat_lift': float(value['retreat_lift']), 'grasp_check': value['grasp_check'],
            'stiff_arm': value['stiff_arm'], 'close_s': float(value['close_s']), 'finish': value['finish']}


SAVED_FILE = 'saved-settings.json'


def save_current_settings(folder) -> dict:
    """Keeps the settings now requested on the page as the ones every new session starts with (a local file, not in Git)."""
    folder = Path(folder)
    current = read_json(folder / 'tuning.json', {})
    if 'settings' not in current:
        raise ValueError('Pas de réglages en cours : le modèle charge encore.')
    write_json(folder / SAVED_FILE, current['settings'])
    return current['settings']


def load_saved_settings(folder, supports_target=True) -> dict:
    """The settings kept with « Garder comme défaut », or {} (no file, or one that is no longer valid)."""
    saved = read_json(Path(folder) / SAVED_FILE, {})
    try:
        return validate_settings(saved, supports_target) if saved else {}
    except (ValueError, TypeError, KeyError):
        return {}


def request_settings(folder, settings, revision, session_id) -> dict:
    """Called by the HTTP thread; this never writes run/stop or touches a model."""
    folder = Path(folder)
    with _request_lock:
        current = read_json(folder / 'tuning.json', {})
        if not current or current.get('session_id') != session_id:
            raise ValueError('La session a changé ou le modèle charge encore. Actualisez la page.')
        if type(revision) is not int or current.get('revision') != revision:
            raise ValueError('Un autre réglage a été reçu. Actualisez les valeurs avant de réessayer.')
        settings = validate_settings(settings, current['supports_target'])
        record = {**current, 'settings': settings, 'revision': revision + 1, 'updated': time.time()}
        write_json(folder / 'tuning.json', record)
        with (folder / 'settings-history.jsonl').open('a', encoding='utf-8') as journal:
            journal.write(json.dumps(record, ensure_ascii=False) + '\n')
        return record


class RuntimeTuning:
    def __init__(self, folder, initial, supports_target=True):
        self.folder = Path(folder)
        self._lock = threading.RLock()
        self._last = {'session_id': uuid.uuid4().hex, 'revision': 0, 'updated': time.time(),
                      'supports_target': bool(supports_target),
                      'settings': validate_settings(initial, supports_target)}
        self._active = dict(self._last['settings'])
        self._prediction_revision = None
        self._effective_noise = None
        write_json(self.folder / 'tuning.json', self._last)
        with (self.folder / 'settings-history.jsonl').open('a', encoding='utf-8') as journal:
            journal.write(json.dumps(self._last, ensure_ascii=False) + '\n')

    def snapshot(self) -> dict:
        with self._lock:
            candidate = read_json(self.folder / 'tuning.json', self._last)
            try:
                if candidate.get('session_id') != self._last['session_id']:
                    raise ValueError('Different session')
                candidate['settings'] = validate_settings(candidate['settings'], self._last['supports_target'])
                if type(candidate['revision']) is not int or candidate['revision'] < self._last['revision']:
                    raise ValueError('Older request')
                self._last = candidate
            except (KeyError, TypeError, ValueError):
                pass  # Keep the last valid request if a file was edited or interrupted externally.
            return copy.deepcopy(self._last)

    def begin_piece(self, drop_offsets=None, triangle_settings=None) -> str:
        with self._lock:
            wanted = self.snapshot()['settings']
            self._active.update({key:wanted[key] for key in PIECE_FIELDS})
            if drop_offsets is not None:
                self._active.update(drop_dx_mm=drop_offsets[0], drop_dy_mm=drop_offsets[1])
            if triangle_settings is not None:
                self._active.update(triangle_aim=triangle_settings[0], triangle_roll=triangle_settings[1])
            return self._active['inference']

    def mark_prediction(self, snapshot, effective_noise):
        with self._lock:
            if snapshot['session_id'] != self._last['session_id']:
                return
            if self._prediction_revision is not None and snapshot['revision'] < self._prediction_revision:
                return
            self._active.update({k: snapshot['settings'][k] for k in FIELDS - PIECE_FIELDS})
            self._prediction_revision = snapshot['revision']
            self._effective_noise = float(effective_noise)

    def status(self) -> dict:
        with self._lock:
            snapshot = self.snapshot()
            return {**snapshot, 'active': dict(self._active), 'prediction_revision': self._prediction_revision,
                    'effective_noise': self._effective_noise,
                    'pending_piece': any(snapshot['settings'][k] != self._active[k] for k in PIECE_FIELDS),
                    'pending_prediction': any(snapshot['settings'][k] != self._active[k] for k in FIELDS - PIECE_FIELDS)}

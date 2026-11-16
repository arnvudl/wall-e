"""Validated live requests, separate acknowledgements and an append-only settings journal."""

from __future__ import annotations

import copy
import json
import math
import threading
import time
import uuid
from pathlib import Path

from robot_control.auto.noise import NoiseProfile
from robot_control.auto.state import read_json, write_json

FIELDS = {'noise_scale', 'near_noise_scale', 'num_steps', 'inference'}
_request_lock = threading.Lock()


def validate_settings(value, supports_target=True) -> dict:
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise ValueError('Envoyez uniquement le hasard, le profil proche, les étapes de calcul et le mode.')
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
    return {'noise_scale': float(noise), 'near_noise_scale': None if near is None else float(near),
            'num_steps': steps, 'inference': value['inference']}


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

    def begin_piece(self) -> str:
        with self._lock:
            self._active['inference'] = self.snapshot()['settings']['inference']
            return self._active['inference']

    def mark_prediction(self, snapshot, effective_noise):
        with self._lock:
            if snapshot['session_id'] != self._last['session_id']:
                return
            if self._prediction_revision is not None and snapshot['revision'] < self._prediction_revision:
                return
            self._active.update({k: snapshot['settings'][k] for k in FIELDS - {'inference'}})
            self._prediction_revision = snapshot['revision']
            self._effective_noise = float(effective_noise)

    def status(self) -> dict:
        with self._lock:
            snapshot = self.snapshot()
            return {**snapshot, 'active': dict(self._active), 'prediction_revision': self._prediction_revision,
                    'effective_noise': self._effective_noise,
                    'pending_piece': snapshot['settings']['inference'] != self._active['inference'],
                    'pending_prediction': any(snapshot['settings'][k] != self._active[k] for k in FIELDS - {'inference'})}

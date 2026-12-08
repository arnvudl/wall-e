"""Loopback automatic-mode page, live settings requests and run/stop commands."""

from __future__ import annotations

import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from robot_control.auto.cells import SHAPES
from robot_control.auto.state import AUTO_DIR, read_json, write_json
from robot_control.auto.runtime import request_settings, save_current_settings, PIECE_FIELDS
from robot_control.auto.ui_status import snapshot as status_snapshot
from robot_control.link.panel import motion_allowed

PAGE = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
CAMERAS = ('pc', 'paysage')                  # cameras the page may fetch besides the top view; add the 4th one here and in dashboard.js
UI_DIR = Path(__file__).resolve().parents[1] / 'ui'
UI_FILES = {'ui.css': 'text/css; charset=utf-8', 'ui.js': 'text/javascript; charset=utf-8', 'chat.js': 'text/javascript; charset=utf-8',
            'loader.js': 'text/javascript; charset=utf-8'}


def encode_camera(image, width: int = 640, quality: int = 70) -> bytes:
    """A camera picture (RGB) as a small JPEG for the page."""
    import cv2
    import numpy as np

    image = np.asarray(image)
    if image.shape[1] > width:
        image = cv2.resize(image, (width, round(image.shape[0] * width / image.shape[1])), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode('.jpg', cv2.cvtColor(image, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])
    return data.tobytes() if ok else b''


def make_handler(folder: Path, camera=None, romo=None, journal=None, observation=None):
    """`camera(name)` returns the last RGB picture of a camera in CAMERAS (the arm's process), or None.
    `journal(since)` returns the arm's append-only journal after message number `since` (see state.Journal)."""
    folder = Path(folder)
    control_lock = threading.Lock()
    encoded: dict[str, tuple[object, bytes]] = {}          # name -> (picture it came from, its JPEG): one encoding per new picture, whatever the number of pages
    encode_lock = threading.Lock()

    def jpeg_of(name):
        image = camera(name)
        if image is None:
            return None
        with encode_lock:
            cached = encoded.get(name)
            if cached is None or cached[0] is not image:
                cached = encoded[name] = (image, encode_camera(image))
            return cached[1]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _local(self):
            port = self.server.server_address[1]
            allowed = (f'127.0.0.1:{port}', f'localhost:{port}')
            return self.headers.get('Host') in allowed and self.headers.get('Origin', 'http://' + allowed[0]) in ['http://' + h for h in allowed]

        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                pass

        def _json(self, code, value):
            self._send(code, json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8'), 'application/json; charset=utf-8')

        def do_GET(self):
            if not self._local():
                return self._json(403, {'error': 'Accès local uniquement.'})
            route = self.path.split('?')[0]
            if route == '/':
                self._send(200, PAGE.encode('utf-8'), 'text/html; charset=utf-8')
            elif route == '/api/journal':
                try:
                    since = int(parse_qs(urlsplit(self.path).query).get('since', ['0'])[0])
                except ValueError:
                    since = 0
                if journal is not None:
                    self._json(200, journal(since))
                else:                                   # no live journal (tests, page alone): the short log of state.json
                    lines = read_json(folder / 'state.json', {}).get('log', [])
                    self._json(200, {'session': 'file', 'next': len(lines), 'lines': [{'n': i, 'text': t} for i, t in enumerate(lines) if i >= since]})
            elif route == '/api/status':
                self._json(200, status_snapshot(read_json(folder / 'state.json', {})).as_json())
            elif route.startswith('/ui/') and route[4:] in UI_FILES:
                self._send(200, (UI_DIR / route[4:]).read_bytes(), UI_FILES[route[4:]])
            elif route == '/romo':
                self._json(200, {'available': False} if romo is None else romo.status())
            elif route == '/dashboard.js':
                self._send(200, Path(__file__).with_name('dashboard.js').read_bytes(), 'text/javascript; charset=utf-8')
            elif route == '/state.json':
                state = read_json(folder / 'state.json', {'status': 'chargement', 'queue': [], 'log': []})
                wanted = read_json(folder / 'tuning.json', {})
                runtime = state.get('runtime', {})
                if wanted and wanted.get('session_id') == runtime.get('session_id'):
                    runtime = dict(runtime)
                    runtime.update(requested=wanted['settings'], revision=wanted['revision'])
                    active = runtime.get('active', {})
                    runtime['pending_piece'] = any(active.get(k) != wanted['settings'][k] for k in PIECE_FIELDS)
                    runtime['pending_prediction'] = any(active.get(k) != wanted['settings'][k] for k in ('noise_scale', 'near_noise_scale', 'num_steps'))
                    state['runtime'] = runtime
                self._json(200, state)
            elif route == '/view.jpg' and (folder / 'view.jpg').is_file():
                self._send(200, (folder / 'view.jpg').read_bytes(), 'image/jpeg')
            elif route.startswith('/cam/') and route.endswith('.jpg') and route[5:-4] in CAMERAS and camera is not None:
                data = jpeg_of(route[5:-4])
                if data is None:
                    self._send(404, b'', 'text/plain')
                else:
                    self._send(200, data, 'image/jpeg')
            else:
                self._send(404, b'', 'text/plain')

        def do_POST(self):
            if not self._local():
                return self._json(403, {'error': 'Commande locale uniquement.'})
            if self.path not in ('/control', '/settings', '/request', '/record', '/off', '/save-settings', '/clear-log', '/reset-stats', '/validate-piece', '/demo', '/romo'):
                return self._json(404, {'error': 'Commande inconnue.'})
            try:
                length = int(self.headers.get('Content-Length') or 0)
                if not 0 < length <= 4096:
                    raise ValueError('Commande vide ou trop longue.')
                body = json.loads(self.rfile.read(length))               # /off sends {}
                if not isinstance(body, dict):
                    raise ValueError('Une commande JSON est attendue.')
                if self.path == '/romo':
                    if romo is None or self.headers.get('Content-Type') != 'application/json':
                        return self._json(404, {'error': 'Romo n’est pas disponible dans cette page.'})
                    done, why = romo.command(body)
                    return self._json(200 if done else 409, {**romo.status(), **({} if done else {'error': why})})
                asked = {'/demo': 'run', '/request': 'shape', '/off': 'off', '/control': 'run' if body.get('run') is True else ''}.get(self.path)
                if asked and romo is not None and not motion_allowed(asked, romo.on):
                    return self._json(409, {'error': 'Romo est activé : éteignez-le (ligne Romo) pour bouger le bras.'})
                if self.path == '/demo':
                    seconds = body.get('seconds')
                    if set(body) != {'seconds'} or type(seconds) is not int or seconds not in (0, 120, 300):
                        raise ValueError('Démo : choisissez 2 minutes, 5 minutes ou en continu.')
                    with control_lock:
                        write_json(folder / 'control.json', {'run': True, 'demo': {'id':uuid.uuid4().hex, 'seconds':seconds}})
                    return self._json(200, {})
                if self.path == '/control':
                    if set(body) != {'run'} or type(body['run']) is not bool:
                        raise ValueError('Marche ou Arrêter doit être explicite.')
                    if not body['run'] and romo is not None and romo.on and romo.automation is not None:
                        romo.automation.fault('Arrêt demandé depuis la page : dialogue interrompu.')
                    with control_lock:
                        write_json(folder / 'control.json', body)
                    return self._json(200, {})
                if self.path == '/record':
                    if set(body) != {'action'} or body['action'] not in ('start', 'stop', 'keep', 'delete'):
                        raise ValueError('Rec, Stop, Garder ou Supprimer.')
                    with control_lock:
                        current = read_json(folder / 'record.json', {'want': False, 'decision': None})
                        if body['action'] in ('start', 'stop'):
                            current = {'want': body['action'] == 'start', 'decision': None}
                        else:
                            current = {**current, 'decision': body['action']}
                        write_json(folder / 'record.json', current)
                    return self._json(200, {})
                if self.path == '/validate-piece':
                    if (set(body) not in ({'n', 'observation_id'}, {'n', 'observation_id', 'conform'})
                            or type(body['n']) is not int or type(body.get('conform', True)) is not bool):
                        raise ValueError('Choisissez une pièce de la file affichée.')
                    with control_lock:
                        current = read_json(folder / 'state.json', {})
                        selected = [p for p in current.get('queue', []) if p['n'] == body['n']
                                    and p.get('observation_id') == body['observation_id']]
                        snapshot = observation() if observation is not None else None
                        if (len(selected) != 1 or snapshot is None or snapshot['image_id'] != body['observation_id']
                                or selected[0]['conform'] == body.get('conform', True) or selected[0].get('shape') not in SHAPES
                                or selected[0]['etat'] != 'attend'):
                            return self._json(409, {'error': 'La vue a changé ou la prise a commencé. Attendez la prochaine image puis validez.'})
                        item = selected[0]
                        pending = read_json(folder / 'manual-validations.json', {}).get('requests', [])
                        if any(e.get('observation_id') == body['observation_id'] and e.get('n') == body['n'] for e in pending):
                            return self._json(409, {'error':'Cette pièce a déjà été validée sur cette image.'})
                        key = uuid.uuid4().hex
                        event = {**item, 'id':key, 'created':time.time(), 'captured_at':snapshot['captured_at'],
                                 'automatic_conform':item['conform'], 'operator_conform':body.get('conform', True), 'image':f'{key}.jpg'}
                        evidence = folder / 'manual-validations'
                        evidence.mkdir(parents=True, exist_ok=True)
                        (evidence / event['image']).write_bytes(snapshot['jpeg'])
                        with (evidence / 'labels.jsonl').open('a', encoding='utf-8') as stream:
                            stream.write(json.dumps(event, ensure_ascii=False) + '\n')
                        write_json(folder / 'manual-validations.json', {'requests':(pending + [event])[-32:]})
                    return self._json(200, {'message':'Validation enregistrée pour la prochaine prise, sans démarrer le bras.'})
                if self.path == '/reset-stats':
                    if body:
                        raise ValueError('La remise à zéro attend un objet JSON vide.')
                    with control_lock:
                        write_json(folder / 'stats-reset.json', {'request': str(time.time_ns())})
                    return self._json(200, {})
                if self.path == '/clear-log':
                    with control_lock:
                        write_json(folder / 'clear.json', {'asked': time.time()})
                    return self._json(200, {})
                if self.path == '/save-settings':
                    with control_lock:
                        return self._json(200, {'settings': save_current_settings(folder)})
                if self.path == '/off':
                    with control_lock:
                        write_json(folder / 'control.json', {'run': False, 'release': True})        # let go, then back to the start pose
                    return self._json(200, {})
                if self.path == '/request':
                    if set(body) != {'shape'} or body['shape'] not in (*SHAPES, 'trash'):
                        raise ValueError('Choisissez une forme (étoile, triangle, hexagone, cercle) ou la poubelle.')
                    with control_lock:
                        write_json(folder / 'control.json', {'run': True, 'want': body['shape']})
                    return self._json(200, {})
                if self.headers.get('Content-Type') != 'application/json':
                    raise ValueError('Envoyez les réglages au format application/json.')
                if set(body) != {'settings', 'revision', 'session_id'}:
                    raise ValueError('Réglages ou identifiant de session manquants.')
                state = read_json(folder / 'state.json', {})
                if not state.get('live_controls') or state.get('runtime', {}).get('session_id') != body['session_id']:
                    return self._json(409, {'error': 'Le modèle charge encore ou la session a changé. Actualisez la page.'})
                result = request_settings(folder, body['settings'], body['revision'], body['session_id'])
                self._json(200, result)
            except (ValueError, TypeError, KeyError) as error:
                self._json(400, {'error': str(error)})

    return Handler


def serve(folder: Path = AUTO_DIR, port: int = 8765, camera=None, romo=None, journal=None, observation=None) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(('127.0.0.1', port), make_handler(folder, camera, romo, journal, observation))


def start_in_thread(folder: Path = AUTO_DIR, port: int = 8765, camera=None, romo=None, journal=None, observation=None) -> ThreadingHTTPServer:
    server = serve(folder, port, camera, romo, journal, observation)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

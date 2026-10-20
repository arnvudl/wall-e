"""Loopback-only dashboard. All rendering and physics stay on the main thread."""

import io
import html
import csv
import json
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from robot_control.simulation.core import JOINTS, LABELS, load_clips, motion_metrics, validate_noise_scale
from robot_control import config


def validate_command(command: dict) -> dict:
    if not isinstance(command, dict):
        raise ValueError('Commande incorrecte.')
    kind = command.get('type')
    if kind in ('pause', 'reset', 'step', 'stop'):
        return {'type': kind}
    if kind == 'jog':
        joint, delta = command.get('joint'), command.get('delta')
        if not isinstance(joint, int) or not 0 <= joint < 6 or not isinstance(delta, (int, float)) or not np.isfinite(delta) or abs(delta) > 5:
            raise ValueError('Déplacement virtuel incorrect.')
        return {'type': kind, 'joint': joint, 'delta': float(delta)}
    if kind == 'clip' and isinstance(command.get('name'), str):
        return {'type': kind, 'name': command['name'][:120]}
    if kind == 'seek' and isinstance(command.get('frame'), int) and 0 <= command['frame'] <= 1_000_000:
        return {'type': kind, 'frame': command['frame']}
    if kind == 'camera' and command.get('name') in ('ensemble', 'dessus', 'pc', 'paysage'):
        return {'type': kind, 'name': command['name']}
    if kind == 'speed' and command.get('value') in (.25, .5, 1., 2.):
        return {'type': kind, 'value': float(command['value'])}
    if kind == 'physics' and isinstance(command.get('value'), bool):
        return {'type': kind, 'value': command['value']}
    if kind in ('benchmark', 'policy'):
        source = command.get('model')
        if not isinstance(source, str) or not source.strip() or len(source) > 500:
            raise ValueError('Indiquez un dossier de modèle ou son dépôt Hugging Face.')
        return {'type': kind, 'model': source.strip(), 'noise': validate_noise_scale(command.get('noise', 0))}
    raise ValueError('Commande inconnue.')


class Dashboard:
    def __init__(self, bank_dir: Path, clips_path: Path | None = None):
        from robot_control.simulation.scene import Cell

        self.cell = Cell()
        self.bank_dir = Path(bank_dir)
        manifest = self.bank_dir / 'bank.json'
        self.bank_label = json.loads(manifest.read_text(encoding='utf-8'))['label'] if manifest.exists() else 'Aucune banque d’observations importée'
        local_model = config.PROJECT_ROOT / 'outputs/diagnostic-smolvla-v1/model'
        self.default_model = str(local_model) if (local_model / 'model.safetensors').exists() else 'Wall-E-Romo/smolvla_formes_v1_step7100'
        path = clips_path or self.bank_dir / 'clips.npz'
        self.clips = load_clips(path) if path.exists() else {}
        self.clip = 'demo' if 'demo' in self.clips else next(iter(self.clips), '')
        self.commands = queue.Queue()
        self.lock = threading.Lock()
        self.images, self.payload = {}, {}
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.proposer = None
        self.source = None
        self.generation = 0
        self.running = True
        self.paused = True
        self.physics = True
        self.frame = 0.
        self.speed = 1.
        self.camera = 'ensemble'
        self.mode = 'clip'
        self.message = 'Prêt. Choisissez un mouvement et appuyez sur Lire.' if self.clips else 'Prêt pour le pilotage virtuel au clavier.'
        self.target = self.cell.state()
        self.policy_trace = None
        self.policy_index = 0
        self.policy_noise = 0.
        self.policy_chunks = 0
        self.policy_log = None
        if self.clip:
            self.cell.set_pose(self.clips[self.clip][0])
            self.target = self.cell.state()

    def _load_proposer(self, source):
        from robot_control.simulation.benchmark import Proposer

        if self.proposer is None or self.source != source:
            self.proposer = Proposer(source)
            self.source = source
        return self.proposer

    def _benchmark(self, command, generation):
        manifest = json.loads((self.bank_dir / 'bank.json').read_text(encoding='utf-8'))
        observations = np.load(self.bank_dir / 'observations.npz', allow_pickle=False)
        model = self._load_proposer(command['model'])
        from robot_control.simulation.benchmark import RUNS_DIR, compare_cycle

        def progress(message):
            if generation == self.generation:
                self.message = message

        clips = compare_cycle(model, manifest, observations, progress)

        output = RUNS_DIR / ('comparaison-' + time.strftime('%Y%m%d-%H%M%S') + '-' + str(time.time_ns() % 1_000_000))
        output.mkdir(parents=True)
        np.savez_compressed(output / 'clips.npz', **clips)
        (output / 'results.json').write_text(json.dumps({'model': command['model'], 'cycle': manifest['cycles'][0],
            'bank': manifest['label'], 'metrics': {name: motion_metrics(trace) for name, trace in clips.items()},
            'limitation': 'Cycle avec observations réelles enregistrées, pas une boucle fermée virtuelle ni une mesure de prise.'}, ensure_ascii=False, indent=2), encoding='utf-8')
        return ('benchmark', generation, clips)

    def _predict(self, source, images, state, noise, generation):
        model = self._load_proposer(source)
        if model.cfg.input_features['observation.state'].shape[0] != 6:
            raise ValueError('La boucle 3D attend un modèle à six valeurs d’état. Utilisez les observations réelles pour un modèle avec posture cible.')
        names = list(model.rename) if model.rename else list(model.cfg.image_features)
        aliases = {'globale': 'dessus', 'gauche': 'pc', 'droite': 'paysage', 'camera1': 'dessus', 'camera2': 'pc', 'camera3': 'paysage'}
        inputs = {}
        for key in names:
            view = key.removeprefix('observation.images.')
            camera = aliases.get(view, view)
            if camera not in images:
                raise ValueError(f'Vue synthétique indisponible : {view}')
            inputs[view] = images[camera]
        trace = model.predict(inputs, state, 'Pick the orange circle and place it in the exchange zone', noise, seed=1000 + self.policy_chunks)
        return ('policy', generation, trace)

    def command(self, command):
        kind = command['type']
        if kind == 'stop':
            self.running = False
        elif kind == 'pause':
            if self.paused and self.mode == 'clip' and self.clip and self.frame >= len(self.clips[self.clip]) - 1:
                self.command({'type': 'reset'})
            self.paused = not self.paused
        elif kind == 'seek':
            if self.mode == 'clip' and self.clip:
                self.frame = float(min(command['frame'], len(self.clips[self.clip]) - 1))
                self.paused = True
                trace = self.clips[self.clip]
                self.cell.reset()
                self.cell.set_pose(trace[0])
                if self.physics:
                    for pose in trace[1:int(self.frame) + 1]:
                        self.cell.step(pose, seconds=1 / 30)
                else:
                    self.cell.set_pose(trace[int(self.frame)])
                self.target = self.cell.state()
        elif kind == 'step':
            self.paused = True
            if self.mode == 'clip' and self.clip:
                self.frame = min(self.frame + 1, len(self.clips[self.clip]) - 1)
                if self.physics:
                    self.cell.step(self.clips[self.clip][int(self.frame)], seconds=1 / 30)
                else:
                    self.cell.set_pose(self.clips[self.clip][int(self.frame)])
                self.target = self.cell.state()
        elif kind in ('reset', 'clip'):
            if kind == 'clip':
                if command['name'] not in self.clips:
                    raise ValueError('Mouvement indisponible.')
                self.clip = command['name']
            self.generation += 1
            self._close_log()
            self.cell.reset()
            self.mode, self.frame, self.paused = 'clip', 0., True
            if self.clip:
                self.cell.set_pose(self.clips[self.clip][0])
            self.target = self.cell.state()
            self.message = 'Mouvement remis au début.'
        elif kind == 'jog':
            self.generation += 1
            self._close_log()
            self.mode, self.paused = 'manual', False
            self.target = self.cell.state()
            self.target[command['joint']] += command['delta']
            self.target = self.cell.mapping.to_robot(self.cell.mapping.to_sim(self.target))
            self.message = f"Pilotage virtuel : {LABELS[command['joint']]}"
        elif kind == 'camera':
            self.camera = command['name']
        elif kind == 'speed':
            self.speed = command['value']
        elif kind == 'physics':
            self.physics = command['value']
        elif kind in ('benchmark', 'policy'):
            if self.future is not None:
                raise ValueError('Un calcul est déjà en cours.')
            self.generation += 1
            generation = self.generation
            self.message = 'Chargement et calcul du modèle… (le premier chargement peut prendre une minute)'
            if kind == 'benchmark':
                if not (self.bank_dir / 'bank.json').exists():
                    raise ValueError('Importez d’abord une banque d’observations réelles.')
                self.future = self.pool.submit(self._benchmark, command, generation)
            else:
                self.mode, self.physics, self.paused = 'policy', True, False
                self._close_log()
                self.policy_chunks = 0
                self.cell.reset()
                observations_path = self.bank_dir / 'observations.npz'
                if observations_path.exists():
                    with np.load(observations_path, allow_pickle=False) as observations:
                        self.cell.set_pose(observations['0_state'])
                self.target = self.cell.state()
                from robot_control.simulation.benchmark import RUNS_DIR

                output = RUNS_DIR / ('scene-' + time.strftime('%Y%m%d-%H%M%S') + '-' + str(time.time_ns() % 1_000_000))
                output.mkdir(parents=True)
                (output / 'config.json').write_text(json.dumps({'model': command['model'], 'noise': command['noise'],
                    'scene': 'approximate', 'real_hardware': False}, indent=2), encoding='utf-8')
                self.policy_log = (output / 'trace.csv').open('w', newline='', encoding='utf-8')
                self.policy_writer = csv.writer(self.policy_log)
                self.policy_writer.writerow(['simulation_time', 'chunk', 'contacts', *['target_' + n for n in JOINTS], *['state_' + n for n in JOINTS]])
                self.policy_source, self.policy_noise = command['model'], command['noise']
                self.policy_trace = None
                self.future = self.pool.submit(self._predict, self.policy_source,
                    {v: self.cell.render(v) for v in ('dessus', 'pc', 'paysage')}, self.cell.state(), self.policy_noise, generation)

    def tick(self):
        while not self.commands.empty():
            try:
                self.command(self.commands.get_nowait())
            except Exception as error:
                self.message = str(error)
        if self.future is not None and self.future.done():
            future, self.future = self.future, None
            try:
                kind, generation, result = future.result()
                if generation == self.generation:
                    if kind == 'benchmark':
                        self.clips = result
                        self.clip = 'stable'
                        self.mode, self.frame, self.paused = 'clip', 0., True
                        self.cell.reset()
                        self.cell.set_pose(result['stable'][0])
                        self.message = 'Cycle complet calculé et sauvegardé. Les images de retour sont celles de l’enregistrement réel.'
                    else:
                        self.policy_trace, self.policy_index = result, 0
                        self.policy_chunks += 1
                        self.message = 'Modèle en boucle fermée sur images synthétiques. Résultat exploratoire.'
            except Exception as error:
                self.message = f'Calcul arrêté : {error}'
                self.paused = True
        if not self.paused:
            if self.mode == 'clip' and self.clip:
                trace = self.clips[self.clip]
                self.frame += self.speed
                if self.frame >= len(trace) - 1:
                    self.frame, self.paused = float(len(trace) - 1), True
                    self.message = 'Cycle terminé. Lire le relance depuis le début.'
                self.target = trace[min(int(self.frame), len(trace) - 1)]
            elif self.mode == 'policy':
                if self.policy_trace is not None and self.policy_index < len(self.policy_trace):
                    self.target = self.policy_trace[self.policy_index]
                    self.policy_index += 1
                elif self.future is None:
                    self.future = self.pool.submit(self._predict, self.policy_source,
                        {v: self.cell.render(v) for v in ('dessus', 'pc', 'paysage')}, self.cell.state(), self.policy_noise, self.generation)
            if self.physics:
                self.cell.step(self.target, seconds=self.speed / 30)
            else:
                self.cell.set_pose(self.target)
            if self.mode == 'policy' and self.policy_log:
                self.policy_writer.writerow([self.cell.data.time, self.policy_chunks, self.cell.data.ncon, *self.target, *self.cell.state()])
                self.policy_log.flush()

    def publish(self):
        from PIL import Image

        images = {}
        for view in dict.fromkeys([self.camera, 'dessus', 'pc', 'paysage']):
            buffer = io.BytesIO()
            Image.fromarray(self.cell.render(view)).save(buffer, format='JPEG', quality=85)
            images[view] = buffer.getvalue()
        payload = {'paused': self.paused, 'physics': self.physics, 'mode': self.mode, 'clip': self.clip,
                   'clips': list(self.clips), 'frame': int(self.frame), 'speed': self.speed,
                   'frames': len(self.clips[self.clip]) if self.clip in self.clips else 0,
                   'camera': self.camera, 'angles': np.round(self.cell.state(), 2).tolist(),
                   'message': self.message, 'busy': self.future is not None,
                   'policy_chunks': self.policy_chunks,
                   'circle': self.cell.circle_status(),
                   'bank_label': self.bank_label,
                   'metrics': motion_metrics(self.clips[self.clip]) if self.clip in self.clips else None}
        with self.lock:
            self.images, self.payload = images, payload

    def close(self):
        self.generation += 1
        self.pool.shutdown(wait=True, cancel_futures=True)
        self._close_log()
        self.cell.close()

    def _close_log(self):
        if self.policy_log is not None:
            self.policy_log.close()
            self.policy_log = None


def handler_for(dashboard, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def _local(self):
            hosts = (f'127.0.0.1:{port}', f'localhost:{port}')
            return self.headers.get('Host') in hosts and self.headers.get('Origin', f'http://127.0.0.1:{port}') in tuple('http://' + h for h in hosts)

        def _respond(self, code, content, content_type):
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if not self._local():
                return self._respond(403, b'Acces local uniquement', 'text/plain')
            path = self.path.split('?')[0]
            if path == '/':
                page = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
                page = page.replace('value="Wall-E-Romo/smolvla_formes_v1_step7100"', 'value="' + html.escape(dashboard.default_model, quote=True) + '"')
                return self._respond(200, page.encode('utf-8'), 'text/html; charset=utf-8')
            if path == '/state':
                with dashboard.lock:
                    payload = json.dumps(dashboard.payload, ensure_ascii=False).encode()
                return self._respond(200, payload, 'application/json; charset=utf-8')
            if path.startswith('/frame/'):
                name = path.removeprefix('/frame/')
                with dashboard.lock:
                    frame = dashboard.images.get(name)
                if frame:
                    return self._respond(200, frame, 'image/jpeg')
            self._respond(404, b'Introuvable', 'text/plain')

        def do_POST(self):
            if not self._local() or self.path != '/command' or self.headers.get('Content-Type') != 'application/json':
                return self._respond(403, b'Commande locale JSON uniquement', 'text/plain')
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 4096:
                    raise ValueError('Commande trop longue.')
                command = validate_command(json.loads(self.rfile.read(length)))
                dashboard.commands.put(command)
                self._respond(200, b'{"ok":true}', 'application/json')
            except (ValueError, TypeError) as error:
                self._respond(400, json.dumps({'error': str(error)}).encode(), 'application/json')

    return Handler


def run_dashboard(bank_dir: Path, port=8765, clips_path=None, open_browser=True):
    import webbrowser

    dashboard = Dashboard(bank_dir, clips_path)
    try:
        server = ThreadingHTTPServer(('127.0.0.1', port), handler_for(dashboard, port))
    except Exception:
        dashboard.close()
        raise
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{port}'
    print(f'Simulateur prêt : {url}\nAucun bras ni aucune caméra physique connecté. Ctrl+C pour fermer.', flush=True)
    if open_browser:
        webbrowser.open(url)
    tick = 0
    try:
        while dashboard.running:
            start = time.perf_counter()
            dashboard.tick()
            if tick % 2 == 0:
                dashboard.publish()
            tick += 1
            time.sleep(max(0, 1 / 30 - (time.perf_counter() - start)))
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
        dashboard.close()

"""Explicit download of a pinned public CAD model; no network access when simulating."""

import hashlib
import json
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from robot_control import config

REVISION = 'a758567c3978dfeefe282ede0500085a48fe8f78'
UPSTREAM = 'https://raw.githubusercontent.com/TheRobotStudio/SO-ARM100/' + REVISION
ASSET_DIR = config.PROJECT_ROOT / 'robot_control_data' / 'simulation' / 'SO101'


def _download(relative: str, target: Path) -> None:
    request = urllib.request.Request(UPSTREAM + '/' + relative, headers={'User-Agent': 'wall-e-simulation'})
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def install_assets(folder: Path = ASSET_DIR) -> Path:
    folder = Path(folder)
    if (folder / 'manifest.json').exists():
        verify_assets(folder)
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    for name in ('so101_new_calib.xml', 'README.md'):
        _download('Simulation/SO101/' + name, folder / name)
    root = ET.parse(folder / 'so101_new_calib.xml').getroot()
    names = {m.get('file') for m in root.findall('./asset/mesh')}
    if any(not name or Path(name).name != name for name in names):
        raise ValueError('Chemin de maillage inattendu dans le modèle public.')
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda name: _download('Simulation/SO101/assets/' + name, folder / 'assets' / name), names))
    files = [folder / 'so101_new_calib.xml', folder / 'README.md', *(folder / 'assets' / n for n in sorted(names))]
    manifest = {'repository': 'https://github.com/TheRobotStudio/SO-ARM100', 'revision': REVISION,
                'files': {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return folder


def verify_assets(folder: Path = ASSET_DIR) -> None:
    manifest_path = Path(folder) / 'manifest.json'
    if not manifest_path.exists():
        raise FileNotFoundError('Modèle 3D manquant. Installez-le avec : so101 sim --install')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('revision') != REVISION:
        raise ValueError('Révision du modèle 3D différente de celle attendue.')
    root = Path(folder).resolve()
    for name, digest in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Modèle 3D incomplet ou modifié : {name}')

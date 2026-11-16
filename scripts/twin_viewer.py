r"""Open the digital twin in the browser: calibrated cameras, mat, SO-101 arm, and the real images of exported episodes.

Usage (PowerShell, from the repo):
  .venv\Scripts\python.exe scripts\export_twin_episode.py CERCLE_V2 10      (once per episode to look at)
  .venv\Scripts\python.exe scripts\twin_viewer.py [--port 8765] [--no-browser]
The page loads three.js from a CDN (internet needed). Nothing is sent anywhere: the server only listens on this PC
(127.0.0.1) and serves the page, the SO-101 model, the calibration and the exported episodes. Ctrl+C stops it.
"""
import argparse
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.scene import load_scene, write_scene_assets  # noqa: E402
from robot_control.twin.viewer import serve  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
ROOTS = {
    "web": PROJECT / "robot_control" / "twin" / "web",
    "model": PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101",
    "calibration": PROJECT / "calibration" / "twin",
    "data": PROJECT / "robot_control_data" / "twin_web",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not (ROOTS["model"] / "so101_new_calib.urdf").is_file():
        print("Modèle du SO-101 absent : git clone https://github.com/TheRobotStudio/SO-ARM100 dans "
              "robot_control_data/so101_model_src/ (seul le dossier Simulation/ sert)")
        return 1
    write_scene_assets(load_scene(), ROOTS["data"] / "scene")   # mat and marker textures drawn from calibration/twin/scene.json
    server = serve(ROOTS, args.port)
    url = f"http://localhost:{args.port}/"
    print(f"Jumeau numérique : {url}   (Ctrl+C pour arrêter)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

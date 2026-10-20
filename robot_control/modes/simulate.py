"""Public entry point for a completely virtual SO-101 test bench."""

import json
from pathlib import Path

from robot_control import config


def run_simulate(args) -> int:
    from robot_control.simulation.assets import install_assets, verify_assets
    from robot_control.simulation.benchmark import BANK_DIR, RUNS_DIR, import_dataset, import_diagnostic, run_benchmark

    bank = args.bank or BANK_DIR
    try:
        if args.install:
            install_assets()
            diagnostic = config.PROJECT_ROOT / 'outputs/diagnostic-smolvla-v1'
            if not (bank / 'bank.json').exists() and (diagnostic / 'noise_ablation_full.npz').exists():
                import_diagnostic(diagnostic, bank)
            print('Modèle 3D installé et vérifié. Lancez : so101 sim')
            return 0
        if args.import_dataset:
            import_dataset(args.import_dataset, bank)
            print(f'Banque d’observations créée : {bank}')
            return 0
        if args.benchmark:
            output = args.output
            if output is None:
                from datetime import datetime
                output = RUNS_DIR / ('benchmark-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
            run_benchmark(args.benchmark, output, bank)
            print(f'Comparaison terminée : {output}\nAfficher ses mouvements : so101 sim --clips "{output / "clips.npz"}"')
            return 0
        verify_assets()
        diagnostic = config.PROJECT_ROOT / 'outputs/diagnostic-smolvla-v1'
        if bank == BANK_DIR and not (bank / 'bank.json').exists() and (diagnostic / 'sample_frames.npz').exists():
            import_diagnostic(diagnostic, bank)
        if args.headless:
            from PIL import Image
            from robot_control.simulation.core import load_clips, motion_metrics
            from robot_control.simulation.scene import Cell

            if not 1 <= args.frames <= 1800:
                raise ValueError('Le test doit contenir de 1 à 1800 images.')
            output = args.output or RUNS_DIR / 'verification'
            output.mkdir(parents=True, exist_ok=True)
            cell = Cell()
            try:
                clips_path = args.clips or bank / 'clips.npz'
                clips = load_clips(clips_path) if clips_path.exists() else {}
                trace = clips.get('demo', next(iter(clips.values()), None))
                if trace is not None:
                    cell.set_pose(trace[0])
                for frame in range(args.frames):
                    target = trace[min(frame, len(trace) - 1)] if trace is not None else cell.state()
                    if args.physics:
                        cell.step(target)
                    else:
                        cell.set_pose(target)
                for camera in ('ensemble', 'dessus', 'pc', 'paysage'):
                    Image.fromarray(cell.render(camera)).save(output / f'{camera}.png')
                report = {'mujoco': cell.mj.__version__, 'frames': args.frames, 'physics': args.physics,
                          'robot_angles': cell.state().tolist(), 'contacts': int(cell.data.ncon),
                          'circle': cell.circle_status(),
                          'clips': {name: motion_metrics(value) for name, value in clips.items()},
                          'limitation': 'Scène et conversion géométrique à valider sur la cellule ; pas une preuve de prise réelle.'}
                (output / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            finally:
                cell.close()
            print(f'Simulation et quatre rendus vérifiés : {output}')
            return 0
        if not 1024 <= args.port <= 65535:
            raise ValueError('Le port local doit être compris entre 1024 et 65535.')
        from robot_control.simulation.server import run_dashboard

        run_dashboard(bank, port=args.port, clips_path=args.clips, open_browser=not args.no_browser)
        return 0
    except ImportError as error:
        print(f'Dépendance du simulateur absente ({error}). Installez : .venv\\Scripts\\python.exe -m pip install -e ".[sim]"')
        return 1
    except (ValueError, FileNotFoundError, OSError) as error:
        print(f'Simulateur : {error}')
        return 1

"""Interactive flows behind the menu entries that chain several steps:
installing a new PC, preparing the data for training, producing the training
commands, and testing a trained model on the arm.

They only orchestrate functions that are tested elsewhere (prepare,
train_commands, test_model, evaluation, camera_check); the arm, the cameras and
the network are needed to run them for real.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Callable

from robot_control import config

Ask = Callable[[str], str]


def _yes(answer: str) -> bool:
    return answer.strip().lower() in ("o", "oui", "y", "yes")


# --------------------------------------------------------------------------- install


def run_install(resolve_port: Callable[[str], str | None], input_fn: Ask = input) -> int:
    """First run on a PC: calibrations from the repo, arm ports, cameras, motor chains."""
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION

    from robot_control.hardware.calibration_sync import install_calibrations
    from robot_control.menu import DEFAULT_FOLLOWER_ID, DEFAULT_LEADER_ID
    from robot_control.modes.camera_check import run_identify
    from robot_control.modes.motors import run_motors
    from robot_control.modes.ports import run_ports

    print("\n=== 1/4 Calibrations des bras (celles des enregistrements, sans recalibrer) ===")
    results = install_calibrations(config.CALIBRATION_REPO_DIR, HF_LEROBOT_CALIBRATION)
    for name, status in results:
        print(f"  {name:<50} {status}")
    if any(status == "différent, conservé" for _, status in results) and _yes(
        input_fn("Une autre calibration existe sur ce PC. La remplacer par celle du dépôt ? (o/N) : ")
    ):
        for name, status in install_calibrations(config.CALIBRATION_REPO_DIR, HF_LEROBOT_CALIBRATION, force=True):
            print(f"  {name:<50} {status}")

    print("\n=== 2/4 Ports des bras ===")
    ports = {arm: resolve_port(arm) for arm in (DEFAULT_FOLLOWER_ID, DEFAULT_LEADER_ID)}
    if all(ports.values()):
        print(f"  Reconnus par leur numéro de série USB : follower {ports[DEFAULT_FOLLOWER_ID]}, leader {ports[DEFAULT_LEADER_ID]}")
    else:
        print("  Bras non reconnus : détection en débranchant un câble à la fois.")
        run_ports(follower_id=DEFAULT_FOLLOWER_ID, leader_id=DEFAULT_LEADER_ID)
        ports = {arm: resolve_port(arm) for arm in ports}

    print("\n=== 3/4 Caméras (reconnues en comparant avec les images de référence) ===")
    run_identify(config.CAMERA_CONFIG_PATH, config.CAMERA_REFERENCES_DIR, input_fn=input_fn)

    print("\n=== 4/4 Chaînes de moteurs ===")
    if ports[DEFAULT_FOLLOWER_ID]:
        run_motors(ports[DEFAULT_FOLLOWER_ID], DEFAULT_FOLLOWER_ID)
    if ports[DEFAULT_LEADER_ID]:
        run_motors(ports[DEFAULT_LEADER_ID], DEFAULT_LEADER_ID, leader=True)

    try:
        import torch

        gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except Exception:
        gpu = None
    print("\nCarte graphique utilisable pour les modèles :", gpu or "aucune (les modèles tourneront sur le processeur : ACT oui, pi0.5 non)")
    print(
        "\nInstallation terminée. Ensuite : menu 2 (garde-fou), puis menu 3 → recaler les caméras sur la référence."
    )
    return 0


# --------------------------------------------------------------------------- prepare


def run_prepare(home: Path, input_fn: Ask = input) -> int:
    from robot_control.modes.prepare import prepare_for_training, proposed_instruction, read_source
    from robot_control.modes.push import list_local_datasets

    local = [d for d in list_local_datasets(home) if not d.name.endswith(("_train", "_test"))]
    if not local:
        print("Aucun enregistrement sur ce PC.")
        return 1
    print("\nEnregistrements disponibles :")
    for i, dataset in enumerate(local, start=1):
        print(f"  {i}. {dataset.name:<25} {dataset.episodes:>4} épisodes")
    picked = input_fn("Lesquels utiliser (numéros séparés par des espaces, Entrée = tous) : ").split()
    chosen = local if not picked else [local[int(p) - 1] for p in picked if p.isdigit() and 1 <= int(p) <= len(local)]
    if not chosen:
        print("Annulé.")
        return 1

    sources, instructions = [], []
    print("\nConsigne de chaque jeu (en anglais, une par forme). Entrée = proposition.")
    for dataset in chosen:
        source = read_source(dataset.root)
        suggestion = proposed_instruction(source)
        typed = input_fn(f"  {source.name} [{suggestion}] : ").strip()
        sources.append(source)
        instructions.append(typed or suggestion)

    name = input_fn("Nom du jeu préparé [formes_v1] : ").strip() or "formes_v1"
    total = sum(s.episodes for s in sources)
    print(
        f"\nRésumé : {len(sources)} jeux, {total} épisodes. Sortie : so101_{name}_train et so101_{name}_test "
        "(1 épisode sur 10 de chaque forme mis de côté pour le test final). Les originaux ne sont pas modifiés."
    )
    if not _yes(input_fn("Lancer la préparation ? (o/N) : ")):
        print("Annulé.")
        return 1
    outputs = prepare_for_training(sources, instructions, name, home)
    for split, root in outputs.items():
        info = json.loads((root / "meta" / "info.json").read_text(encoding="utf-8"))
        print(f"  {split:5} : {info['total_episodes']} épisodes, {info['total_frames']} images -> {root}")
    print("\nÉtape suivante : envoyer les deux sur Hugging Face (Données → Envoyer), puis Entraînement.")
    return 0


# --------------------------------------------------------------------------- training commands


def run_train_commands(home: Path, input_fn: Ask = input) -> int:
    from robot_control.modes.train_commands import (
        GPU_PRICES,
        RECIPES,
        estimate_hours,
        plain_command,
        runpod_script,
        steps_for,
    )

    keys = list(RECIPES)
    print("\nModèle à entraîner :")
    for i, key in enumerate(keys, start=1):
        print(f"  {i}. {RECIPES[key].label}")
    choice = input_fn("> ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(keys):
        print("Annulé.")
        return 1
    recipe = RECIPES[keys[int(choice) - 1]]

    name = input_fn("Jeu de données préparé [formes_v1] : ").strip() or "formes_v1"
    dataset_repo = f"{config.HF_ORG}/so101_{name.lower()}_train"
    info_path = Path(home) / "helmo-ia" / f"so101_{name}_train" / "meta" / "info.json"
    if info_path.exists():
        frames = json.loads(info_path.read_text(encoding="utf-8"))["total_frames"]
    else:
        typed = input_fn("Jeu introuvable sur ce PC. Nombre d'images d'entraînement [90000] : ").strip()
        frames = int(typed) if typed.isdigit() else 90_000
    typed = input_fn(f"Nombre de passages sur les données [{recipe.epochs:g}] : ").strip().replace(",", ".")
    try:
        passes = float(typed) if typed else recipe.epochs
    except ValueError:
        passes = recipe.epochs
    if passes != recipe.epochs and passes > 0:
        recipe = replace(recipe, epochs=passes)
    steps = steps_for(int(frames * 0.9), recipe.batch_size, recipe.epochs)  # 10 % kept for validation
    model_repo = f"{config.HF_ORG}/{recipe.model_prefix}_{name.lower()}"

    print(f"\n{recipe.label}")
    print(f"  {frames} images, lots de {recipe.batch_size}, {recipe.epochs} passages → {steps} étapes")
    for gpu in recipe.gpus:
        hours = estimate_hours(recipe, int(frames * 0.9), gpu)
        if hours:
            low, high = hours
            print(f"  {gpu:5} ({GPU_PRICES[gpu]:.2f} $/h) : ≈ {low:.1f} à {high:.1f} h, soit ≈ {low * GPU_PRICES[gpu]:.1f} à {high * GPU_PRICES[gpu]:.1f} $ (estimation ±50 %)")
    if recipe.gated_tokenizer:
        print("  ⚠ pi0.5 : le compte Hugging Face doit avoir accepté la licence de google/paligemma-3b-pt-224.")

    out_dir = config.PROJECT_ROOT / "outputs" / "train"
    out_dir.mkdir(parents=True, exist_ok=True)
    job = model_repo.split("/")[-1]
    script_path = out_dir / f"{job}_runpod.sh"
    script_path.write_text(runpod_script(recipe, dataset_repo, model_repo, steps), encoding="utf-8", newline="\n")
    command_path = out_dir / f"{job}_commande_ecole.txt"
    command_path.write_text(plain_command(recipe, dataset_repo, model_repo, steps) + "\n", encoding="utf-8")
    print(f"\nScript Runpod (copier-coller dans le terminal du pod) : {script_path}")
    print(f"Commande seule (serveur de l'école) : {command_path}")
    print(f"Le modèle arrivera sur https://huggingface.co/{model_repo}")
    return 0


# --------------------------------------------------------------------------- test a model


def _policy_info(repo: str) -> tuple[str, list[str]]:
    from huggingface_hub import hf_hub_download

    cfg = json.loads(Path(hf_hub_download(repo, "config.json")).read_text(encoding="utf-8"))
    images = [k for k, v in (cfg.get("input_features") or {}).items() if v.get("type") == "VISUAL"]
    return cfg.get("type", "?"), images


def run_test_model(
    follower_port: str,
    follower_id: str,
    leader_port: str | None,
    leader_id: str,
    cameras: dict[str, int],
    camera_backend: str | None,
    run_tool: Callable[[str, list[str]], int],
    input_fn: Ask = input,
) -> int:
    from robot_control.modes.evaluation import append_trial, format_summary, summarize
    from robot_control.modes.prepare import SHAPE_INSTRUCTIONS
    from robot_control.modes.test_model import RTC_TYPES, VLA_TYPES, camera_mismatch, rollout_command
    from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA

    last_path = config.PROJECT_ROOT / "robot_control_data" / "last_model.txt"
    last = last_path.read_text(encoding="utf-8").strip() if last_path.exists() else f"{config.HF_ORG}/smolvla_formes_v1"
    repo = input_fn(f"Modèle Hugging Face [{last}] : ").strip() or last
    try:
        policy_type, model_cameras = _policy_info(repo)
    except Exception as error:
        print(f"Modèle illisible ({error}). Vérifiez le nom et la connexion à Hugging Face (hf auth login).")
        return 1
    last_path.parent.mkdir(parents=True, exist_ok=True)
    last_path.write_text(repo, encoding="utf-8")

    rename = CAMERA_RENAME_SMOLVLA if any(k.endswith("camera1") for k in model_cameras) else None
    missing = camera_mismatch(model_cameras, rename, cameras)
    if missing:
        print(
            f"Ce modèle attend les caméras {', '.join(missing)}, que ce PC ne fournit pas "
            f"(caméras configurées : {', '.join(cameras)}). Modèle entraîné avec une autre installation ?"
        )
        return 1

    task = ""
    if policy_type in VLA_TYPES:
        options = sorted(set(SHAPE_INSTRUCTIONS.values()))
        print("Consigne :")
        for i, instruction in enumerate(options, start=1):
            print(f"  {i}. {instruction}")
        typed = input_fn("Numéro, ou consigne tapée : ").strip()
        task = options[int(typed) - 1] if typed.isdigit() and 1 <= int(typed) <= len(options) else typed

    try:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        device = "cpu"
    if device == "cpu" and policy_type in ("pi05", "pi0"):
        print("pi0.5 sur le processeur serait beaucoup trop lent : utilisez le PC avec la carte graphique.")
        return 1
    print(f"Modèle {policy_type} sur {device}.")

    mode = input_fn(
        "1 = essais notés (le modèle seul)   2 = correction au leader (DAgger)   "
        "3 = asynchrone, sans pause entre les paquets (SmolVLA)   "
        "4 = v2 : posture cible, pièces effacées, dépose rejouée [1] : "
    ).strip() or "1"
    if mode == "3":
        return _run_async_trials(
            repo, policy_type, follower_port, follower_id, cameras, camera_backend, device, task, input_fn
        )
    if mode == "2":
        if not leader_port:
            print("Le bras leader n'est pas détecté.")
            return 1
        name = input_fn("Nom du jeu de corrections [corrections_v1] : ").strip() or "corrections_v1"
        print("Espace = pause / reprise du modèle, Tab = début / fin de correction au leader, Échap = fin.")
        command = rollout_command(
            repo, policy_type, follower_port, follower_id, cameras, camera_backend, device, task=task,
            rtc=policy_type in RTC_TYPES, rename_map=rename, strategy="dagger",
            leader_port=leader_port, leader_id=leader_id, dataset_name=name,
        )
        return run_tool("lerobot-rollout", command)

    duration = input_fn("Durée d'un essai en secondes [40] : ").strip()
    command = rollout_command(
        repo, policy_type, follower_port, follower_id, cameras, camera_backend, device, task=task,
        duration_s=int(duration) if duration.isdigit() else 40, rtc=policy_type in RTC_TYPES, rename_map=rename,
    )
    results_path = config.PROJECT_ROOT / "robot_control_data" / "evaluations.csv"
    model_label = repo.split("/")[-1]
    v2_case = None
    if mode == "4":
        if policy_type in RTC_TYPES:
            print("Le mode v2 passe par l'inférence synchrone : pas pour pi0 / pi0.5.")
            return 1
        print("Avant la première pièce : so101 vide (photo de la cellule vide, caméras à leur place définitive).")
        typed = input_fn("Case de dépose dans la zone d'échange (1_1, 1_2, 2_1, 2_2) [1_1] : ").strip() or "1_1"
        v2_case = f"case_{typed}"
    trace = viewer = False
    if policy_type not in RTC_TYPES:  # the trace hooks the synchronous inference only
        trace = input_fn("Garder chaque essai dans Rerun (ce que le modèle a prévu, à revoir ensuite) ? (O/n) : ").strip().lower() != "n"
        if trace:
            viewer = input_fn("Le voir aussi en direct pendant l'essai ? Plus lourd pour le PC (o/N) : ").strip().lower() == "o"
    while True:
        if input_fn("\nPlacez la pièce, bras au repos. Entrée = lancer un essai, q = terminer : ").strip().lower() == "q":
            break
        trial = None
        if v2_case:
            import subprocess
            import sys

            from robot_control.modes.test_model import TRIALS_DIR, trial_file, v2_rollout_argv

            trial = trial_file(TRIALS_DIR, model_label) if trace else None
            subprocess.call(v2_rollout_argv(sys.executable, v2_case, command, trial))
        elif trace:
            import subprocess
            import sys

            from robot_control.modes.test_model import TRIALS_DIR, traced_rollout_argv, trial_file

            trial = trial_file(TRIALS_DIR, model_label)
            subprocess.call(traced_rollout_argv(sys.executable, trial, command, viewer))
        else:
            run_tool("lerobot-rollout", command)
        verdict = input_fn("Résultat : r = réussi, e = échec, a = ne pas compter : ").strip().lower()
        if trial is not None:
            from robot_control.modes.test_model import mark_trial

            kept = mark_trial(trial, verdict)
            if kept:
                print(f"Essai gardé : {kept}  (revoir : so101 rerun ouvrir \"{kept}\")")
        if verdict in ("r", "e"):
            append_trial(results_path, model_label, task, verdict == "r")
            print(format_summary([line for line in summarize(results_path) if line["model"] == model_label]))
    return 0


def _run_async_trials(repo, policy_type, follower_port, follower_id, cameras, camera_backend, device, task, input_fn) -> int:
    import sys

    from robot_control.modes.async_inference import DEFAULT_NOISE_SCALE, client_command, run_async, server_command
    from robot_control.modes.evaluation import append_trial, format_summary, summarize

    if policy_type != "smolvla":
        print("Le mode asynchrone n'est prévu ici que pour SmolVLA.")
        return 1
    try:
        import grpc  # noqa: F401
    except ImportError:
        print(r'Il manque grpcio : .venv\Scripts\python.exe -m pip install "lerobot[async]"')
        return 1
    typed = input_fn(f"Bruit de départ de SmolVLA : 1 = normal, 0.3 = presque trois fois moins [{DEFAULT_NOISE_SCALE:g}] : ").strip().replace(",", ".")
    try:
        noise = float(typed) if typed else DEFAULT_NOISE_SCALE
    except ValueError:
        noise = DEFAULT_NOISE_SCALE
    port = 8080
    server = server_command(sys.executable, str(config.PROJECT_ROOT / "scripts" / "policy_server.py"), port=port)
    client = client_command(repo, follower_port, follower_id, cameras, camera_backend, device, task, port)
    results_path = config.PROJECT_ROOT / "robot_control_data" / "evaluations.csv"
    model_label = repo.split("/")[-1] + f"_async_bruit{noise:g}"
    while True:
        if input_fn("\nPlacez la pièce, bras au repos. Entrée = lancer un essai (Ctrl+C l'arrête), q = terminer : ").strip().lower() == "q":
            break
        run_async(server, client, sys.executable, port, noise_scale=noise)
        verdict = input_fn("Résultat : r = réussi, e = échec, a = ne pas compter : ").strip().lower()
        if verdict in ("r", "e"):
            append_trial(results_path, model_label, task, verdict == "r")
            print(format_summary([line for line in summarize(results_path) if line["model"] == model_label]))
    return 0

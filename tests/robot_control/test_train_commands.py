from robot_control.modes.train_commands import (
    RECIPES,
    estimate_hours,
    plain_command,
    runpod_script,
    steps_for,
    train_arguments,
)


def test_steps_cover_the_requested_number_of_epochs():
    assert steps_for(90_000, 32, 3) == 8_500   # 8 437.5 rounded up to a multiple of 100
    assert steps_for(80_000, 8, 8) == 80_000


def test_every_recipe_holds_out_validation_episodes_and_pushes_the_model():
    for recipe in RECIPES.values():
        args = train_arguments(recipe, "Wall-E-Romo/so101_formes_v1_train", "Wall-E-Romo/x_formes_v1", 5000, "/workspace/outputs")
        assert ("--dataset.eval_split=0.1" in args) == (recipe.eval_split > 0)   # smolvla_reg: our own test set instead
        assert "--policy.push_to_hub=true" in args and "--policy.repo_id=Wall-E-Romo/x_formes_v1" in args
        assert "--dataset.image_transforms.enable=true" in args


def test_the_last_periodic_checkpoint_is_the_final_one():
    # LeRobot also saves after the final step: a save_freq that does not divide the steps adds a
    # near-duplicate checkpoint (≈ 9 GB for pi0.5, on the pod and on Hugging Face).
    for steps in (8_600, 7_200, 90_900, 5_000):
        args = train_arguments(RECIPES["pi05"], "d", "m", steps, "o")
        save_freq = int(next(a for a in args if a.startswith("--save_freq=")).split("=")[1])
        assert steps % save_freq == 0 and steps // save_freq == 5
    for steps in (19_700, 20_000):
        args = train_arguments(RECIPES["smolvla"], "d", "m", steps, "o")
        save_freq = int(next(a for a in args if a.startswith("--save_freq=")).split("=")[1])
        assert steps % save_freq == 0 and steps // save_freq == RECIPES["smolvla"].checkpoints


def test_models_are_pushed_to_private_repositories():
    # Without it LeRobot creates a public repo (that is how act_hexagone ended up public).
    for recipe in RECIPES.values():
        assert "--policy.private=true" in train_arguments(recipe, "d", "m", 5000, "o")


def test_smolvla_renames_the_cameras_and_pi05_does_not():
    smol = train_arguments(RECIPES["smolvla"], "d", "m", 5000, "o")
    pi = train_arguments(RECIPES["pi05"], "d", "m", 5000, "o")
    assert any(a.startswith("--rename_map=") and "camera1" in a for a in smol)
    # With --policy.pretrained_path the keys come from the dataset; a rename map would break the first batch.
    assert not any(a.startswith("--rename_map") for a in pi)


def test_shortened_trainings_shorten_the_learning_rate_schedule():
    pi = train_arguments(RECIPES["pi05"], "d", "m", 8500, "o")
    assert "--policy.scheduler_decay_steps=8500" in pi
    assert "--policy.scheduler_warmup_steps=850" in pi


def test_cost_estimate_is_a_range_and_unknown_gpu_gives_none():
    low, high = estimate_hours(RECIPES["pi05"], 90_000, "A100")
    assert 0 < low < high
    assert estimate_hours(RECIPES["pi05"], 90_000, "L4") is None


def test_runpod_script_installs_python_312_and_keeps_everything_on_the_volume():
    script = runpod_script(RECIPES["pi05"], "Wall-E-Romo/so101_formes_v1_train", "Wall-E-Romo/pi05_formes_v1", 8500)
    assert "uv venv --python 3.12" in script
    assert "export HF_HOME=/workspace/hf" in script
    assert "paligemma" in script
    assert "nohup lerobot-train" in script


def test_runpod_script_sends_every_checkpoint_to_a_private_repo_while_training():
    script = runpod_script(RECIPES["pi05"], "Wall-E-Romo/so101_formes_v1_train", "Wall-E-Romo/pi05_formes_v1", 8500)
    assert "TRAIN_PID=$!" in script
    assert 'hf upload "Wall-E-Romo/pi05_formes_v1_step$((10#$step))" "$dir/pretrained_model" --private' in script
    assert "/workspace/outputs/pi05_formes_v1/checkpoints" in script
    assert "/workspace/upload_pi05_formes_v1.log" in script


def test_plain_command_quotes_the_rename_map():
    command = plain_command(RECIPES["smolvla"], "d", "m", 5000)
    assert command.startswith("lerobot-train ")
    assert "'--rename_map={" in command


def test_runpod_script_quotes_arguments_that_contain_spaces():
    script = runpod_script(RECIPES["smolvla"], "d", "m", 5000)
    assert "'--rename_map={" in script


def test_smolvla_trains_for_about_twenty_thousand_steps_with_ten_checkpoints():
    # The SmolVLA blog fine-tunes SO-100 data for 20 000 steps at batch 64 (our first run: 7 100 steps,
    # about 5 passes); with more passes, more checkpoints let us pick the best one from the validation curve.
    recipe = RECIPES["smolvla"]
    steps = steps_for(int(100_000 * 0.9), recipe.batch_size, recipe.epochs)
    assert 15_000 <= steps <= 25_000
    assert recipe.checkpoints == 10


def test_runpod_script_sends_the_training_journal_so_it_can_be_read_without_the_pod():
    script = runpod_script(RECIPES["smolvla"], "Wall-E-Romo/so101_formes_v2_cible_train", "Wall-E-Romo/smolvla_formes_v2_cible", 7300)
    assert 'hf upload "Wall-E-Romo/smolvla_formes_v2_cible_journal"' in script
    assert "/workspace/train_smolvla_formes_v2_cible.log" in script and "nvidia-smi" in script
    upload = next(line for line in script.splitlines() if line.strip().startswith("hf upload") and "_journal" in line)
    assert "--private" in upload


def test_the_regularised_smolvla_learns_every_episode_with_weight_decay():
    reg = train_arguments(RECIPES["smolvla_reg"], "d", "m", 5000, "o")
    assert "--policy.optimizer_weight_decay=0.01" in reg
    assert not any(a.startswith(("--dataset.eval_split", "--eval_steps")) for a in reg)
    assert "--policy.path=lerobot/smolvla_base" in reg and "--save_freq=500" in reg
    plain = train_arguments(RECIPES["smolvla"], "d", "m", 5000, "o")
    assert "--dataset.eval_split=0.1" in plain and not any("weight_decay" in a for a in plain)

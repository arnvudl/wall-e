from robot_control.modes.diagnose import analyse, chunk_metrics, format_report, parse_training_log

LOG = """
INFO step:1K smpl:64K ep:200 epch:0.71 loss:0.600 grdn:2.1 lr:1.0e-04 updt_s:0.3 data_s:0.5
INFO step 400: eval_loss=0.3000
INFO step:2K smpl:128K ep:400 epch:1.42 loss:0.300 grdn:1.0 lr:1.0e-04 updt_s:0.3 data_s:0.5
INFO step 800: eval_loss=0.2500
INFO step 1200: eval_loss=0.2000
INFO step 1600: eval_loss=0.2100
INFO step 2000: eval_loss=0.2300
INFO step 2400: eval_loss=0.2400
INFO step:3K smpl:192K ep:600 epch:2.1 loss:0.100 grdn:1.0 lr:1.0e-04 updt_s:0.3 data_s:0.5
"""


def test_the_log_gives_train_losses_and_exact_validation_points():
    train, evals = parse_training_log(LOG)
    assert train == [(1000, 0.6), (2000, 0.3), (3000, 0.1)]
    assert evals == [(400, 0.3), (800, 0.25), (1200, 0.2), (1600, 0.21), (2000, 0.23), (2400, 0.24)]


def test_best_validation_step_and_the_overfitting_are_found():
    train, evals = parse_training_log(LOG)
    report = analyse(train, evals, checkpoint_steps=[800, 1500, 2400])
    assert report.best_step == 1200 and report.best_eval == 0.2
    assert report.suggested_checkpoint == 1500     # nearest saved step to the best one
    assert any("sur-apprentissage" in line for line in report.advice)
    assert "1200" in format_report(report)


def test_a_curve_still_falling_says_to_train_longer():
    train, evals = [(1000, 0.5)], [(400, 0.4), (800, 0.3), (1200, 0.2)]
    report = analyse(train, evals)
    assert any("encore" in line for line in report.advice)


def test_a_flat_curve_says_more_passes_will_not_help():
    evals = [(i * 400, 0.2 + (0.0005 if i % 2 else 0.0)) for i in range(1, 13)]
    report = analyse([(1000, 0.1)], evals)
    assert any("plafonne" in line for line in report.advice)


def test_empty_log_gives_a_clear_message():
    report = analyse([], [])
    assert report.best_step is None and "aucune" in format_report(report).lower()


def test_chunk_metrics_measure_error_spread_between_noise_draws_and_roughness():
    truth = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]
    same = [truth, truth]
    m = chunk_metrics(same, truth)
    assert m["error"] == 0.0 and m["spread"] == 0.0 and m["roughness"] == 0.0
    shifted = [[[0.0, 1.0], [1.0, 1.0], [2.0, 1.0]], [[0.0, -1.0], [1.0, -1.0], [2.0, -1.0]]]
    m = chunk_metrics(shifted, truth)
    assert m["error"] == 0.5 and m["spread"] == 0.5   # one of the two joints is off by 1
    zigzag = [[[0.0, 0.0], [1.0, 0.0], [0.0, 0.0]]]
    assert chunk_metrics(zigzag, truth)["roughness"] == 1.0   # |0 - 2 + 0| on one of the two joints


def test_boundary_jump_compares_the_gap_between_two_chunks_with_a_normal_step():
    from robot_control.modes.diagnose import boundary_jump

    smooth_a = [[0.0], [1.0], [2.0]]
    smooth_b = [[3.0], [4.0], [5.0]]
    assert boundary_jump(smooth_a, smooth_b) == 1.0          # the gap equals one normal step
    assert boundary_jump(smooth_a, [[12.0], [13.0], [14.0]]) == 10.0   # the arm would jump ten steps at once

import numpy as np

from robot_control.twin.plates import build_plate, composite


def frames_with_a_moving_square(count=12, size=(60, 80)):
    """A fixed textured background and a bright square that sits somewhere else in every frame."""
    rng = np.random.default_rng(0)
    background = rng.integers(40, 120, (*size, 3), dtype=np.uint8)
    samples = []
    for k in range(count):
        image = background.copy()
        mask = np.zeros(size, bool)
        x = 5 + 5 * k
        image[20:35, x:x + 12] = 250
        mask[20:35, x:x + 12] = True
        samples.append((image, mask))
    return background, samples


def test_the_plate_is_the_background_without_the_moving_object():
    background, samples = frames_with_a_moving_square()
    plate, known = build_plate(samples, min_samples=3)
    assert known.all()
    assert np.abs(plate.astype(int) - background.astype(int)).max() <= 1


def test_a_pixel_that_was_always_covered_is_unknown():
    background, samples = frames_with_a_moving_square()
    always = [(image.copy(), mask | _block()) for image, mask in samples]
    plate, known = build_plate(always, min_samples=3)
    assert not known[:5, :5].any() and known[40:, 40:].all()


def _block():
    mask = np.zeros((60, 80), bool)
    mask[:5, :5] = True
    return mask


def test_the_composite_keeps_the_real_background_and_draws_the_simulated_object():
    plate = np.full((60, 80, 3), 90, np.uint8)
    simulated = np.full((60, 80, 3), 10, np.uint8)
    simulated[10:20, 10:20] = 200                                     # the arm, rendered
    dynamic = np.zeros((60, 80), bool)
    dynamic[10:20, 10:20] = True
    result = composite(simulated, dynamic, plate, np.ones((60, 80), bool))
    assert (result[10:20, 10:20] == 200).all()                        # the simulated object
    assert (result[30:40, 30:40] == 90).all()                         # the real background, not the simulated empty scene


def test_where_the_plate_is_unknown_the_simulation_fills_in():
    plate = np.full((60, 80, 3), 90, np.uint8)
    simulated = np.full((60, 80, 3), 10, np.uint8)
    known = np.ones((60, 80), bool)
    known[:5, :5] = False
    result = composite(simulated, np.zeros((60, 80), bool), plate, known)
    assert (result[:5, :5] == 10).all() and (result[10:, 10:] == 90).all()

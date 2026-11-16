import numpy as np

from robot_control.twin.export import build_meta, frame_name, subsample


def test_every_nth_frame_is_kept_with_its_original_index():
    assert subsample(10, every=3) == [0, 3, 6, 9]
    assert subsample(1, every=2) == [0]


def test_frame_files_are_named_by_camera_and_position():
    assert frame_name("dessus", 7) == "dessus_0007.jpg"


def test_the_metadata_lets_the_page_replay_the_episode():
    states = np.arange(30, dtype=float).reshape(5, 6)
    actions = states + 0.5
    meta = build_meta("CERCLE_V2", 4, fps=30, every=2, states=states, actions=actions, cameras=["dessus", "pc"])
    assert meta["dataset"] == "CERCLE_V2" and meta["episode"] == 4
    assert meta["fps"] == 15.0                       # one exported frame every 2 -> half the frame rate
    assert meta["frames"] == 3 and meta["cameras"] == ["dessus", "pc"]
    assert meta["state"][1] == states[2].tolist()    # frames 0, 2, 4 are kept
    assert meta["action"][2] == actions[4].tolist()
    assert meta["files"]["pc"][1] == "pc_0001.jpg"


def test_the_piece_of_an_episode_is_described_in_exported_frames():
    from robot_control.twin.export import piece_info

    info = piece_info("circle", start=(0.11, -0.17), end=(0.40, -0.12), pick=203, release=251, every=2)
    assert info == {"shape": "circle", "start": [0.11, -0.17], "end": [0.4, -0.12], "pick": 101, "release": 125}
    assert piece_info("star", None, None, None, None, every=2) is None
    assert piece_info("hexagon", start=(0.1, -0.1), end=None, pick=10, release=20, every=2)["end"] is None

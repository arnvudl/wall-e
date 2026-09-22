from robot_control.hardware.bus import MockBus, MotorCalibration


def test_read_positions_returns_initial_positions_for_all_motors():
    bus = MockBus(initial_positions={"shoulder_pan": 2048, "gripper": 500})

    positions = bus.read_positions()

    assert positions == {"shoulder_pan": 2048, "gripper": 500}


def test_write_goal_position_updates_the_readable_position():
    bus = MockBus(initial_positions={"shoulder_pan": 2048})

    bus.write_goal_position("shoulder_pan", 2100)

    assert bus.read_positions() == {"shoulder_pan": 2100}


def test_write_goal_position_uses_write_behavior_to_simulate_faulty_hardware():
    # Simulates a motor that undershoots every commanded move by 500 ticks.
    bus = MockBus(
        initial_positions={"elbow_flex": 1000},
        write_behavior=lambda motor, commanded: commanded - 500,
    )

    bus.write_goal_position("elbow_flex", 2000)

    assert bus.read_positions() == {"elbow_flex": 1500}


def test_read_calibration_returns_the_calibration_given_at_construction():
    calibration = {
        "shoulder_pan": MotorCalibration(homing_offset=10, range_min=100, range_max=4000),
    }
    bus = MockBus(initial_positions={"shoulder_pan": 2048}, calibration=calibration)

    assert bus.read_calibration() == calibration

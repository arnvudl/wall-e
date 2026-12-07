"""The Romo <-> IA protocol, without network or hardware."""

import dataclasses

import pytest

from robot_control.link.protocol import Local, Phase, State, feed, on_local, on_message

CENTRE = (50, 50, 0)


def run(state, *inputs):
    """Strings are messages from Romo, Local objects are facts confirmed on our side."""
    sent = []
    for item in inputs:
        step = on_local(state, item) if isinstance(item, Local) else on_message(state, item)
        state = step.state
        sent += step.send
    return state, sent


def started():
    return run(State(), "ROMO_ONLINE", "START")[0]


def piece(shape):
    return (f"DEMANDE,{shape}", Local("AVAILABLE"), "ZONE_OK", Local("PLACED", CENTRE), "RESERVE_ZONE", "ZONE_LIBRE")


def replies(shape):
    return ["RESERVE_ZONE", f"FORME_PRESENTE,{shape},50,50,0", "ZONE_OK", "ACK"]


def test_pierres_full_script_with_two_puzzles():
    shapes = ["ETOILE", "ROND", "HEXAGONE", "TRIANGLE"] * 2
    inputs = ["ROMO_ONLINE", "START"] + [item for s in shapes for item in piece(s)] + ["STOP"]
    state, sent = run(State(), *inputs)
    assert sent == ["IA_ONLINE", "START_OK"] + [reply for s in shapes for reply in replies(s)] + ["STOP_OK"]
    assert state.phase is Phase.ARRET


def test_nothing_announces_the_piece_before_our_arm_confirms_it_is_placed_and_clear():
    state, sent = run(started(), "DEMANDE,ETOILE", Local("AVAILABLE"), "ZONE_OK")
    assert sent == ["RESERVE_ZONE"] and state.phase is Phase.DEPOSE


@pytest.mark.parametrize("phase", list(Phase))
def test_zone_ok_is_only_sent_for_a_reservation_after_the_piece_is_announced(phase):
    messages = ["ROMO_ONLINE", "START", "STOP", "ZONE_OK", "ZONE_LIBRE", "RESERVE_ZONE", "DEMANDE,ETOILE",
                "PIECE_NON_DETECTEE,ETOILE"]
    state = State(phase=phase, shape="ETOILE")
    for message in messages:
        allowed = phase is Phase.ATTENTE_RESERVATION and message == "RESERVE_ZONE"
        assert ("ZONE_OK" in on_message(state, message).send) is allowed
    for kind in ("AVAILABLE", "ABSENT", "PLACED", "CORRECTED", "FAULT"):
        assert "ZONE_OK" not in on_local(state, Local(kind, CENTRE)).send


def test_both_sides_asking_for_the_zone_is_a_fault():
    state, _ = run(started(), "DEMANDE,ETOILE", Local("AVAILABLE"))
    step = on_message(state, "RESERVE_ZONE")
    assert step.send == ("ABANDON_IA",) and step.state.phase is Phase.DEFAUT


@pytest.mark.parametrize("hello", ["ROMO_ONLINE", "START"])
def test_romo_restarting_in_the_middle_of_a_session_is_a_fault(hello):
    step = on_message(in_romo_zone(), hello)
    assert step.send == ("ABANDON_IA",) and step.state.phase is Phase.DEFAUT


def test_a_fault_is_final_and_nothing_is_sent_afterwards():
    state, first = run(in_romo_zone(), Local("FAULT"))
    assert first == ["ABANDON_IA"]                   # announced once, then silence
    after, sent = run(state, "ROMO_ONLINE", "START", "ZONE_LIBRE", "RESERVE_ZONE", "STOP", Local("AVAILABLE"),
                      Local("PLACED", CENTRE))
    assert sent == [] and after.phase is Phase.DEFAUT


def test_an_early_or_repeated_local_event_is_dropped_not_kept_for_later():
    state, sent = run(started(), "DEMANDE,ETOILE", Local("PLACED", CENTRE), Local("AVAILABLE"), "ZONE_OK")
    assert sent == ["RESERVE_ZONE"] and state.phase is Phase.DEPOSE
    state, sent = run(state, Local("PLACED", CENTRE), Local("PLACED", CENTRE))
    assert sent == ["FORME_PRESENTE,ETOILE,50,50,0"]


@pytest.mark.parametrize("pose", [None, (50, 50), (50, 50, 0, 1), (50.5, 50, 0), (float("nan"), 50, 0), (True, 50, 0),
                                  (101, 50, 0), (50, -1, 0), (50, 50, 180), (50, 50, -181)])
def test_an_invalid_pose_sends_nothing(pose):
    state, _ = run(started(), "DEMANDE,ETOILE", Local("AVAILABLE"), "ZONE_OK")
    step = on_local(state, Local("PLACED", pose))
    assert step.send == () and step.state == state


def test_missing_piece_then_romo_asks_again():
    state, sent = run(started(), "DEMANDE,ROND", Local("ABSENT"), "DEMANDE,ROND", Local("AVAILABLE"))
    assert sent == ["FORME_ABSENTE", "RESERVE_ZONE"] and state.phase is Phase.ATTENTE_ZONE


def in_romo_zone():
    return run(started(), *piece("ETOILE")[:-1])[0]


def test_piece_not_detected_sends_corrected_coordinates():
    state, sent = run(in_romo_zone(), "PIECE_NON_DETECTEE,ETOILE", Local("CORRECTED", (55, 48, 0)),
                      "RESERVE_ZONE", "ZONE_LIBRE")
    assert sent == ["FORME_PRESENTE,ETOILE,55,48,0", "ZONE_OK", "ACK"] and state.phase is Phase.LIBRE


def test_a_fourth_correction_for_the_same_piece_is_a_fault():
    state = in_romo_zone()
    for _ in range(3):
        state, _ = run(state, "PIECE_NON_DETECTEE,ETOILE", Local("CORRECTED", CENTRE), "RESERVE_ZONE")
    assert run(state, "PIECE_NON_DETECTEE,ETOILE")[0].phase is Phase.DEFAUT


def test_the_next_piece_gets_its_three_corrections_again():
    state = in_romo_zone()
    for _ in range(3):
        state, _ = run(state, "PIECE_NON_DETECTEE,ETOILE", Local("CORRECTED", CENTRE), "RESERVE_ZONE")
    state, _ = run(state, "ZONE_LIBRE", *piece("ROND")[:-1])
    assert state.retries == 0
    assert run(state, "PIECE_NON_DETECTEE,ROND")[0].phase is Phase.CORRECTION


@pytest.mark.parametrize("message", ["PIECE_NON_DETECTEE,ROND", "DEMANDE,CARRE", "DEMANDE", "N_IMPORTE", ""])
def test_unknown_or_out_of_sequence_messages_send_nothing_and_change_nothing(message):
    state = in_romo_zone()
    step = on_message(state, message)
    assert step.send == () and step.state == state and step.note


def test_stop_in_the_middle_of_a_transfer_is_a_fault_without_stop_ok():
    step = on_message(in_romo_zone(), "STOP")
    assert step.send == ("ABANDON_IA",) and step.state.phase is Phase.DEFAUT


def test_a_repeated_hello_before_start_is_answered_again():
    assert run(State(), "ROMO_ONLINE", "ROMO_ONLINE")[1] == ["IA_ONLINE", "IA_ONLINE"]


def test_states_are_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        State().phase = Phase.LIBRE


def test_framing_handles_split_and_grouped_messages():
    first, rest = feed(b"", b"ROMO_ONL")
    assert first == () and rest == b"ROMO_ONL"
    second, rest = feed(rest, b"INE@\r\n START@ZONE")
    assert second == ("ROMO_ONLINE", "START") and rest == b"ZONE"


def test_the_size_limit_is_per_message_not_per_packet():
    messages, rest = feed(b"", b"ACK@" * 200)
    assert len(messages) == 200 and rest == b""


@pytest.mark.parametrize("data", [b"A" * 257, b"A" * 257 + b"@", b"\xff@"])
def test_framing_refuses_oversized_or_non_ascii_input(data):
    with pytest.raises(ValueError):
        feed(b"", data)


def test_failed_pick_notifies_absence_then_accepts_a_new_request():
    from robot_control.link.protocol import on_local, on_message, Local, State, Phase
    step = on_local(State(Phase.DEPOSE, 'TRIANGLE'), Local('PICK_FAILED'))
    assert step.send == ('FORME_ABSENTE',) and step.state.phase is Phase.ATTENTE_DEMANDE
    assert on_message(step.state, 'DEMANDE,ROND').state.phase is Phase.DEMANDEE
    assert not on_local(State(Phase.ROMO_EN_ZONE, 'TRIANGLE'), Local('PICK_FAILED')).send

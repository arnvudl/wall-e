from robot_control.safety.confirm import confirm_workspace_clear


def test_returns_true_when_operator_types_oui():
    assert confirm_workspace_clear(prompt=lambda message: "oui") is True


def test_returns_false_when_operator_types_anything_else():
    assert confirm_workspace_clear(prompt=lambda message: "non") is False
    assert confirm_workspace_clear(prompt=lambda message: "") is False

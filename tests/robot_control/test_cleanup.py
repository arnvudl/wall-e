"""After the clean-up: the removed command is gone, and a new PC still gets MuJoCo (twin, translator v3)."""

import re
import tomllib
from pathlib import Path

import pytest

from robot_control.cli import build_parser

ROOT = Path(__file__).resolve().parents[2]


def test_the_old_workshop_command_is_gone_and_the_cell_commands_stay():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["sim"])
    for command in ("auto --follower-id a --leader-id b", "vide", "cameras"):
        assert build_parser().parse_known_args(command.split())[0].mode == command.split()[0]


def test_every_extra_asked_by_the_installer_exists_and_installs_mujoco():
    extras = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]
    asked = re.findall(r'\$extras = "([^"]+)"', (ROOT / "scripts" / "setup.ps1").read_text(encoding="utf-8-sig"))
    assert asked
    for line in asked:
        names = line.split(",")
        assert set(names) <= set(extras) and "sim" in names
    assert "mujoco==3.16.0" in extras["sim"]

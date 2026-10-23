"""A syntax error in a module no test imports (the menu workflows, the scripts) only shows up in front of the arm."""

import py_compile
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted([*(ROOT / "robot_control").rglob("*.py"), *(ROOT / "scripts").glob("*.py")])


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_the_file_compiles_without_warnings(path, tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        py_compile.compile(str(path), cfile=str(tmp_path / "out.pyc"), doraise=True)

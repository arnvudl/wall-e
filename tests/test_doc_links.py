"""Every link to a document of the repository leads somewhere (ADR-003): Markdown links in README.md, AGENTS.md,
CHANGELOG.md, communication/ and docs/, and the `docs/...` paths named in those files and in the code. The history
lines of CHANGELOG.md (plain text, not links) describe what existed at the time and are not checked."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MARKDOWN = [ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "CHANGELOG.md", *sorted((ROOT / "communication").rglob("*.md")),
            *sorted((ROOT / "docs").rglob("*.md"))]
NAMED = [ROOT / "README.md", ROOT / "AGENTS.md", *sorted((ROOT / "docs").rglob("*.md")),
         *sorted((ROOT / "robot_control").rglob("*.py")), *sorted((ROOT / "scripts").rglob("*.py"))]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
DOCS_PATH = re.compile(r"(?<![\w/.-])docs/[\w./-]*[\w/]")


def _target(text: str) -> str | None:
    if re.match(r"^[a-z]+:", text) or text.startswith("#"):
        return None                                               # web address, mail or anchor in the same page
    return text.split("#", 1)[0]


def broken_links() -> list[str]:
    broken = []
    for path in MARKDOWN:
        inside_code = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.lstrip().startswith("```"):
                inside_code = not inside_code
            if inside_code:
                continue
            for match in LINK.finditer(line):
                target = _target(match.group(1))
                if target and not (path.parent / target).exists():
                    broken.append(f"{path.relative_to(ROOT)}:{number}: {match.group(1)}")
    return broken


def broken_paths() -> list[str]:
    broken = []
    for path in NAMED:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for match in DOCS_PATH.finditer(line):
                name = match.group(0).rstrip(".")
                if line[match.end():match.end() + 2].lstrip("-").startswith("…"):
                    continue                                      # a pattern such as docs/architecture/0X-…md
                if not (ROOT / name).exists():
                    broken.append(f"{path.relative_to(ROOT)}:{number}: {name}")
    return broken


@pytest.mark.parametrize("check", [broken_links, broken_paths])
def test_no_dead_link_to_a_document(check):
    assert check() == []

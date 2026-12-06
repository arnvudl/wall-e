"""The new pages: loading status, the journal as a conversation, the page files, the opt-in iPad mode."""

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from robot_control.auto.ui_status import StatusSnapshot, snapshot
from robot_control.auto.state import AutoState, Journal
from robot_control.auto.web import start_in_thread

ROOT = Path(__file__).resolve().parents[2]


def test_status_is_loading_until_every_step_is_done():
    assert snapshot(None).phase == "loading" and not snapshot({}).ready
    assert not snapshot({"status": "arrêté", "updated": 0.0}).steps[2].done        # updated is 0.0 until something real is published
    state = {"status": "arrêté", "updated": 1.0}
    partial = snapshot(state)
    assert [s.key for s in partial.steps if s.done] == ["server", "cell", "cameras"] and not partial.ready
    full = snapshot({**state, "live_controls": True, "runtime": {"session_id": "s"}})
    assert full.ready and full.phase == "ready" and all(s.done for s in full.steps)


def test_status_snapshot_is_immutable_and_json():
    value = snapshot({"status": "x"})
    with pytest.raises(FrozenInstanceError):
        value.ready = True                                    # type: ignore[misc]
    assert isinstance(value, StatusSnapshot) and isinstance(value.steps, tuple)
    assert json.loads(json.dumps(value.as_json()))["steps"][0] == {"key": "server", "label": "Serveur", "done": True}


@pytest.fixture
def served(tmp_path):
    server = start_in_thread(tmp_path, 0)
    yield f"http://127.0.0.1:{server.server_address[1]}", tmp_path
    server.shutdown()


def get(url):
    return json.loads(urllib.request.urlopen(url).read())


def test_api_status_goes_from_loading_to_ready(served):
    base, folder = served
    assert get(base + "/api/status")["phase"] == "loading"          # no state.json yet
    (folder / "state.json").write_text(json.dumps({"status": "arrêté", "updated": 1, "live_controls": True, "runtime": {"x": 1}}), encoding="utf-8")
    assert get(base + "/api/status")["ready"] is True


def test_page_and_ui_files_are_served_and_nothing_else(served):
    base, _ = served
    page = urllib.request.urlopen(base + "/").read().decode("utf-8")
    assert "SO-101 · WALL-E" in page and 'id="loader"' in page and '<script>' not in page          # CSP: no inline script
    for name, kind in (("ui.css", "text/css"), ("ui.js", "javascript"), ("chat.js", "javascript"), ("loader.js", "javascript")):
        response = urllib.request.urlopen(f"{base}/ui/{name}")
        assert kind in response.headers["Content-Type"] and len(response.read()) > 200
    for bad in ("/ui/../auto/state.py", "/ui/secret.txt", "/ui/"):
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(base + bad)
        assert error.value.code == 404


def test_every_control_id_used_by_the_script_exists_in_the_page():
    import re

    page = (ROOT / "robot_control/auto/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "robot_control/auto/dashboard.js").read_text(encoding="utf-8")
    ids = set(re.findall(r"""\$\('([A-Za-z0-9_]+)'\)""", script)) | set(re.findall(r"""toggle:'([A-Za-z]+)'""", script))
    ids |= {i for i in re.findall(r"box:'([A-Za-z]+)'", script)}
    missing = sorted(i for i in ids if f'id="{i}"' not in page)
    assert missing == [], missing


def test_every_page_route_has_a_section_and_a_nav_entry():
    page = (ROOT / "robot_control/auto/dashboard.html").read_text(encoding="utf-8")
    for route in ("cellule", "journal", "reglages/*", "romo", "reglages/motion", "reglages/grasp", "reglages/recognition", "reglages/model", "reglages/performance"):
        assert f'data-route="{route}"' in page, route
    for target in ("#/cellule", "#/journal", "#/reglages/motion", "#/romo"):
        assert f'href="{target}"' in page


def test_touch_targets_are_at_least_44px():
    css = (ROOT / "robot_control/ui/ui.css").read_text(encoding="utf-8")
    assert "button{" in css and "min-height:44px" in css.split("button{", 1)[1].split("}", 1)[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_journal_becomes_a_conversation_between_romo_and_wall_e():
    done = subprocess.run(["node", str(ROOT / "tests/robot_control/ui_chat_check.js")], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0 and done.stdout.strip() == "ok", done.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("name", ["chat.js", "loader.js", "ui.js"])
def test_ui_scripts_parse(name):
    assert subprocess.run(["node", "--check", str(ROOT / "robot_control/ui" / name)], capture_output=True, timeout=30).returncode == 0


def test_default_mode_stays_loopback_only(served):
    base, _ = served
    request = urllib.request.Request(base + "/state.json", headers={"Host": "192.168.1.20:80"})
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request)
    assert error.value.code == 403


def test_journal_numbers_messages_and_returns_only_the_new_ones():
    journal = Journal()
    for i in range(20):
        journal.append(f"ligne {i}")
    everything = journal.since(0)
    assert len(everything["lines"]) == 20 and everything["next"] == 20 and everything["lines"][0] == {"n": 0, "text": "ligne 0"}
    assert [m["n"] for m in journal.since(17)["lines"]] == [17, 18, 19]
    assert journal.since(20)["lines"] == [] and journal.since(20)["next"] == 20


def test_journal_keeps_the_500_newest_and_a_clear_starts_a_new_session():
    journal = Journal()
    for i in range(700):
        journal.append(str(i))
    lines = journal.since(0)["lines"]
    assert len(lines) == 500 and lines[0]["n"] == 200 and lines[-1] == {"n": 699, "text": "699"}     # numbers keep rising
    old = journal.session
    journal.reset()
    assert journal.session != old and journal.since(0) == {"session": journal.session, "next": 0, "lines": []}


def test_the_state_log_feeds_the_journal_beyond_the_12_lines_of_state_json(tmp_path):
    state = AutoState(tmp_path)
    for i in range(30):
        state.log(f"ligne {i}")
    assert len(state.data["log"]) == state.keep_lines < 30
    assert len(state.journal.since(0)["lines"]) == 30 and state.journal.since(0)["lines"][-1]["text"].endswith("ligne 29")
    session = state.journal.session
    state.clear_log()
    assert state.journal.session != session and state.journal.since(0)["lines"] == []


def test_api_journal_route_uses_the_live_journal_and_since(tmp_path):
    journal = Journal()
    for i in range(5):
        journal.append(f"x{i}")
    server = start_in_thread(tmp_path, 0, journal=journal.since)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert [m["n"] for m in get(base + "/api/journal?since=3")["lines"]] == [3, 4]
        assert get(base + "/api/journal?since=oops")["next"] == 5                      # a bad number is read as 0, never an error
    finally:
        server.shutdown()


def test_api_journal_without_a_live_journal_falls_back_to_state_json(served):
    base, folder = served
    (folder / "state.json").write_text(json.dumps({"log": ["a", "b", "c"]}), encoding="utf-8")
    assert [m["text"] for m in get(base + "/api/journal?since=1")["lines"]] == ["b", "c"]


def test_each_new_camera_picture_is_encoded_once_for_all_pages(tmp_path, monkeypatch):
    import numpy as np

    from robot_control.auto import web

    calls = []
    monkeypatch.setattr(web, "encode_camera", lambda image, *a, **k: calls.append(1) or b"jpg")
    pictures = {"pc": np.zeros((4, 4, 3), np.uint8)}
    server = start_in_thread(tmp_path, 0, camera=pictures.get)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        for _ in range(6):                                                   # six page loads, one picture
            assert urllib.request.urlopen(base + "/cam/pc.jpg").read() == b"jpg"
        assert len(calls) == 1
        pictures["pc"] = np.ones((4, 4, 3), np.uint8)                       # a new picture: one more encoding
        urllib.request.urlopen(base + "/cam/pc.jpg").read()
        assert len(calls) == 2
        with pytest.raises(urllib.error.HTTPError) as error:                 # only the listed cameras are served
            urllib.request.urlopen(base + "/cam/secret.jpg")
        assert error.value.code == 404
    finally:
        server.shutdown()


def test_polling_stops_when_the_tab_is_hidden_and_cameras_only_run_on_the_cell_page():
    script = (ROOT / "robot_control/auto/dashboard.js").read_text(encoding="utf-8")
    assert "document.hidden" in script and "visibilitychange" in script
    assert "setTimeout(tick" not in script and "setTimeout(pollRomo" not in script   # all go through later()
    assert "!onCell()" in script


def test_ui_script_shows_the_right_page_at_load_and_the_loader_never_indexes_a_negative_scene():
    ui = (ROOT / "robot_control/ui/ui.js").read_text(encoding="utf-8")
    assert "  apply();" in ui                       # without this call every page is visible at once (seen in review)
    loader = (ROOT / "robot_control/ui/loader.js").read_text(encoding="utf-8")
    assert "Math.max(0, (now - started)" in loader


def test_gemini_is_gone_from_the_page_and_the_server(served):
    base, _ = served
    for name in ("robot_control/auto/dashboard.html", "robot_control/auto/dashboard.js", "robot_control/auto/web.py", "robot_control/modes/auto_mode.py"):
        text = (ROOT / name).read_text(encoding="utf-8").lower()
        assert "gemini" not in text and "vision-compare" not in text and "visioncomparison" not in text, name
    assert not (ROOT / "robot_control/auto/vision_compare.py").exists()
    for route in ("/vision-compare", "/vision-compare/image.jpg"):
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(base + route)
        assert error.value.code == 404


def test_camera_switches_share_one_line_and_settings_use_the_whole_page():
    css = (ROOT / "robot_control/ui/ui.css").read_text(encoding="utf-8")
    assert "grid-template-columns:repeat(3,1fr)" in css.split(".switches{", 1)[1].split("}", 1)[0]          # Dessus | Paysage | PC on one row
    assert "max-width:720px" not in css                                                                      # no empty right half on the settings pages
    assert "background:var(--bg)" in css.split(".foot{", 1)[1].split("}", 1)[0]                              # the sticky Appliquer bar hides what scrolls under it

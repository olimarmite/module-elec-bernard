"""`bernard --json main monitor`: the log and card events, no board needed."""
import json
import subprocess
import sys

from bernard.boards.main import card_event, classify_line


def test_classify_line():
    assert classify_line("BONUS:amp started") == ("bonus", "info", "amp started")
    assert classify_line("DEBUG:i2c ok") == ("main", "debug", "i2c ok")
    assert classify_line("ERROR:sd fail") == ("main", "error", "sd fail")
    assert classify_line("Started !") == ("main", "info", "Started !")


def test_card_event():
    assert card_event("bonus: SD card inserted") is True
    assert card_event("bonus: SD card removed") is False
    assert card_event("TAP") is None


def test_monitor_bad_port_is_json_events():
    """The UI contract: an error event, then done, and only JSON on stdout."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "main", "-p", "/dev/bernard-absent", "monitor"],
        capture_output=True, text=True, timeout=20)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert "/dev/bernard-absent" in events[0]["text"]
    assert events[-1] == {"event": "done", "ok": False}


def test_mpris_bad_port_is_json_events():
    """`bernard --json main mpris`: the same contract, no D-Bus touched."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "main", "-p", "/dev/bernard-absent", "mpris"],
        capture_output=True, text=True, timeout=20)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert events[-1] == {"event": "done", "ok": False}

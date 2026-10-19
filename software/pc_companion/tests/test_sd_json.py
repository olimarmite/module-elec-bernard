"""`bernard --json sd`: the devices, inspect and burn events, no card needed."""
import json
import subprocess
import sys
import tempfile


def run_sd(*args, stdin=None):
    return subprocess.run([sys.executable, "-m", "bernard", "--json", "sd", *args],
                          capture_output=True, text=True, timeout=30, input=stdin)


def test_devices_ends_with_done():
    run = run_sd("devices")
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    assert events[-1] == {"event": "done", "ok": True}
    for event in events[:-1]:
        assert event["event"] == "state" and event["name"] == "disk"
        assert event["path"].startswith("/dev/") and event["size"] > 0


def test_burn_refuses_an_unknown_disk():
    run = run_sd("burn", "--device", "/dev/bernard-absent", "--plan", "-", stdin="[]")
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert "bernard-absent" in events[0]["text"]
    assert events[-1] == {"event": "done", "ok": False}


def test_inspect_empty_file_is_no_directory():
    """Any file that is not a bonus card: no directory, no tracks, done."""
    with tempfile.NamedTemporaryFile(suffix=".bin") as empty:
        run = run_sd("inspect", empty.name)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    assert events[0]["event"] == "state" and events[0]["name"] == "card"
    assert events[0]["directory"] is False
    assert events[-1] == {"event": "done", "ok": True}


def test_session_serves_requests_on_stdin():
    """The UI's card session: one process, one done per request, no sudo for devices."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "sd", "session"],
        input='{"cmd": "devices"}\n{"cmd": "quit"}\n', capture_output=True, text=True, timeout=30)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    for event in events[:-2]:
        assert event["event"] == "state" and event["name"] == "disk"
    assert events[-2] == {"event": "done", "ok": True}   # the devices request
    assert events[-1] == {"event": "done", "ok": True}   # the quit

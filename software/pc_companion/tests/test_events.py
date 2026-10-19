"""The UI contract: --json output, no board needed."""
import io
import json
import subprocess
import sys

from bernard.events import Emitter


def lines(json_mode, action):
    out = io.StringIO()
    action(Emitter(json_mode, out))
    return out.getvalue().splitlines()


def test_json_events():
    events = [json.loads(line) for line in lines(True, lambda e: (e.progress(42, "x", eta=3), e.done()))]
    assert events == [{"event": "progress", "progress": 42, "step": "x", "eta": 3}, {"event": "done", "ok": True}]


def test_human_mode_has_no_json():
    assert lines(False, lambda e: e.progress(42, "x")) == ["[ 42 %] x"]


def test_cli_json_error_and_exit_code():
    run = subprocess.run([sys.executable, "-m", "bernard", "--json", "--port", "/dev/nope", "flash", "main"],
                         capture_output=True, text=True, timeout=30)
    events = [json.loads(line) for line in run.stdout.splitlines()]  # stdout: JSON only
    assert [e["event"] for e in events] == ["error", "done"]
    assert events[-1]["ok"] is False and run.returncode == 1

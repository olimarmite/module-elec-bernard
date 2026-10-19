"""The `bernard` command line: global options before the commands that have their own parser."""
import json
import subprocess
import sys

from bernard.cli import _split_globals


def test_globals_in_any_order():
    assert _split_globals(["--port", "/dev/x", "--json", "main", "monitor"]) == ("main", True, "/dev/x", ["monitor"])
    assert _split_globals(["--json", "--port=/dev/y", "sd", "devices"]) == ("sd", True, "/dev/y", ["devices"])
    assert _split_globals(["main", "--port", "/dev/z", "ping"]) == ("main", False, None, ["--port", "/dev/z", "ping"])
    assert _split_globals(["--json"]) == (None, True, None, [])


def test_port_before_main_reaches_its_parser():
    """`bernard --port X main ping` used to fail with "unrecognized arguments: ping"."""
    result = subprocess.run([sys.executable, "-m", "bernard", "--port", "/dev/no-such-port", "--json",
                             "main", "ping"], capture_output=True, text=True, timeout=30)
    assert "unrecognized arguments" not in result.stderr
    assert result.returncode == 1
    assert result.stdout.strip().splitlines()[-1] == '{"event": "done", "ok": false}'


def test_ports_is_json():
    result = subprocess.run([sys.executable, "-m", "bernard", "--json", "ports"],
                            capture_output=True, text=True, timeout=30)
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    assert lines[-1] == {"event": "done", "ok": True}
    assert all(e["event"] in ("state", "log", "done") for e in lines)


def test_mpris_extra_fields():
    from bernard.boards.main import extra_from_props
    props = {"Metadata": {"xesam:album": "Debut", "mpris:artUrl": "file:///tmp/cover%20art.jpg"}}
    assert extra_from_props(props) == {"album": "Debut", "art": "/tmp/cover art.jpg"}
    assert extra_from_props({"Metadata": {"mpris:artUrl": "data:x"}})["art"] == ""
    assert extra_from_props(None) == {"album": "", "art": ""}

"""The UI runner with fake commands, no Flet and no board needed."""
import asyncio
import sys

from bernard.ui.runner import Run


def collect(script):
    run = Run([], program=[sys.executable, "-c", script])

    async def go():
        return [event async for event in run.events()]
    return asyncio.run(go()), run


def test_events_and_ok():
    events, run = collect('print(\'{"event": "progress", "progress": 50, "step": "x"}\'); '
                          'print(\'{"event": "done", "ok": true}\')')
    assert [e["event"] for e in events] == ["progress", "done"] and run.ok is True


def test_crash_becomes_error():
    events, run = collect('import sys; sys.stderr.write("boom"); sys.exit(3)')
    assert events[-1]["event"] == "error" and run.ok is False and "boom" in run.stderr


def test_non_json_line_is_a_log():
    events, _ = collect('print("hello"); print(\'{"event": "done", "ok": true}\')')
    assert events[0] == {"event": "log", "level": "debug", "text": "hello"}

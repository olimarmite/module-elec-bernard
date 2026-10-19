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


def test_cancel_stops_the_tools_too():
    """A cancelled command's children (avrdude, dd) die with it: the run ends at once."""
    script = 'import subprocess, sys; print("{}", flush=True); subprocess.run([sys.executable, "-c", "import time; time.sleep(60)"])'
    run = Run([], program=[sys.executable, "-c", script])

    async def go():
        async for event in run.events():
            if event.get("event") != "error":
                run.cancel()
        return run.ok
    assert asyncio.run(asyncio.wait_for(go(), 10)) is False


def test_send_after_exit_does_not_raise():
    run = Run([], program=[sys.executable, "-c", "pass"])

    async def go():
        async for _ in run.events():
            pass
        await run.send("quit")
    asyncio.run(go())


def test_send_before_start_is_buffered():
    """A line sent before the first event (e.g. the burn plan) reaches the command."""
    script = ('import sys; print("got " + sys.stdin.readline().strip()); '
              'print(\'{"event": "done", "ok": true}\')')
    run = Run([], program=[sys.executable, "-c", script])

    async def go():
        await run.send("the plan")  # the process does not exist yet: buffered
        return [event async for event in run.events()]
    events = asyncio.run(go())
    assert run.ok is True
    assert events[0] == {"event": "log", "level": "debug", "text": "got the plan"}

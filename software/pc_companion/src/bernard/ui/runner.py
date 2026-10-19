"""Runs a `bernard --json` command in a subprocess and yields its events.

The UI's only way to do something with the robot (ARCHITECTURE.md, "UI
contract"): no blocking call, the command's stderr kept for "Show details".
"""
import asyncio
import json
import sys


class Run:
    """One running command. `async for event in run.events()`; then `run.ok`."""

    def __init__(self, args, program=None):
        self.command = program or [sys.executable, "-m", "bernard", "--json", *args]
        self.process = None
        self.stderr = ""
        self.ok = None

    async def events(self):
        self.process = await asyncio.create_subprocess_exec(
            *self.command, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stderr_task = asyncio.create_task(self.process.stderr.read())
        async for raw in self.process.stdout:
            try:
                event = json.loads(raw)
            except ValueError:
                event = {"event": "log", "level": "debug", "text": raw.decode(errors="replace").rstrip()}
            if event.get("event") == "done":
                self.ok = bool(event.get("ok"))
            yield event
        await self.process.wait()
        self.stderr = (await stderr_task).decode(errors="replace")
        if self.ok is None:  # crashed before its done event
            self.ok = False
            yield {"event": "error", "text": "the command stopped unexpectedly", "hint": "see the details"}

    async def send(self, line):
        """A command line on stdin (consoles: play, vol 120, quit)."""
        if self.process and self.process.stdin:
            self.process.stdin.write((line + "\n").encode())
            await self.process.stdin.drain()

    def cancel(self):
        if self.process and self.process.returncode is None:
            self.process.terminate()

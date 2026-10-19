"""Runs a `bernard --json` command in a subprocess and yields its events.

The UI's only way to do something with the robot (ARCHITECTURE.md, "UI
contract"): no blocking call, the command's stderr kept for "Show details".
"""
import asyncio
import json
import os
import signal
import sys


class Run:
    """One running command. `async for event in run.events()`; then `run.ok`."""

    def __init__(self, args, program=None):
        self.command = program or [sys.executable, "-m", "bernard", "--json", *args]
        self.process = None
        self.pending = []  # lines sent before the process started (e.g. the burn plan)
        self.stderr = ""
        self.ok = None

    async def events(self):
        # its own process group: cancel() stops its tools too (make, avrdude, dd), which
        # would otherwise keep the port and the stderr pipe open after it
        self.process = await asyncio.create_subprocess_exec(
            *self.command, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=hasattr(os, "killpg"))
        if self.pending:  # send() was called before the first event: flush them now
            self.process.stdin.write("".join(line + "\n" for line in self.pending).encode())
            self.pending.clear()
            await self.process.stdin.drain()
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
        """A command line on stdin (consoles: play, vol 120, quit; the burn plan).
        Buffered if the process has not started yet."""
        if self.process and self.process.stdin:
            try:
                self.process.stdin.write((line + "\n").encode())
                await self.process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass  # the command has ended: events() reports how
        else:
            self.pending.append(line)

    def cancel(self):
        if self.process and self.process.returncode is None:
            if hasattr(os, "killpg"):
                try:
                    os.killpg(self.process.pid, signal.SIGTERM)  # the command and its tools
                except ProcessLookupError:
                    pass  # already gone
            else:
                self.process.terminate()

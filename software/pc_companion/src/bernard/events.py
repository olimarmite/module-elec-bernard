"""Events: what a command reports, for a terminal or for the UI.

Every command reports through an Emitter, never with print():
  - human mode (default): readable lines in a terminal
  - JSON mode (`bernard --json ...`): one JSON object per line on stdout,
    read by the UI (see ../../ARCHITECTURE.md, "UI contract")

The five event kinds, and their fields (any extra field is allowed):
  state     {"event": "state", "name": "...", ...}         a state changed (music, connection, card...)
  progress  {"event": "progress", "progress": 0..100, "step": "...", "eta": s}
  log       {"event": "log", "level": "info|warn|debug|error", "text": "..."}
  error     {"event": "error", "text": "...", "hint": "..."}   the command failed, it stops
  done      {"event": "done", "ok": true|false}                always the last line
"""
import json
import sys
import time


class Emitter:
    def __init__(self, json_mode=False, out=sys.stdout):
        self.json_mode = json_mode
        self.out = out
        self.start = time.monotonic()

    def _write(self, event, fields, human):
        if self.json_mode:
            self.out.write(json.dumps({"event": event, **fields}, ensure_ascii=False) + "\n")
        elif human is not None:
            self.out.write(human + "\n")
        self.out.flush()

    def state(self, name, human=None, **fields):
        self._write("state", {"name": name, **fields}, human)

    def progress(self, progress, step="", eta=None, **fields):
        extra = {"eta": eta} if eta is not None else {}
        self._write("progress", {"progress": progress, "step": step, **extra, **fields},
                    f"[{progress:3.0f} %] {step}")

    def log(self, text, level="info", **fields):
        self._write("log", {"level": level, "text": text, **fields},
                    f"{time.monotonic() - self.start:7.2f} {text}")

    def error(self, text, hint=None):
        extra = {"hint": hint} if hint else {}
        self._write("error", {"text": text, **extra}, f"error: {text}" + (f" ({hint})" if hint else ""))

    def done(self, ok=True):
        self._write("done", {"ok": ok}, None)

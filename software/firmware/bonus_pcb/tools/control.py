#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyserial>=3.5"]
# ///
"""Remote control for the bonus_pcb board over its USB serial console.

  uv run tools/control.py                 # /dev/ttyUSB0
  uv run tools/control.py --port /dev/ttyUSB1 --verbose

Keys:  left/right  previous/next track      up/down  volume +-1 dB
       1..9        play track N             space    pause / resume
       m           mute / unmute            h        help from the board
       q           quit

Shows the playlist, the track being played and a live status line. Opening the port
resets the board (DTR), so the playlist restarts from track 1. The keys are forwarded
as single bytes: the firmware treats a few isolated bytes as keys, a burst (>= 32) as a
PC audio stream (tools/stream.py), so keep only one of these tools on the port.
"""
import argparse
import os
import re
import select
import shutil
import sys
import termios
import time
import tty

import serial

FLOW_TAG, FLOW_LEN = 0x02, 7
ARROWS = {"\x1b[A": "+", "\x1b[B": "-", "\x1b[C": "n", "\x1b[D": "p"}
PASS = set("np+-m 123456789h")
STATUS = re.compile(r"t=(\w+) underruns=(\w+) state=(\w+) fault1=(\w+) "
                    r"(?:sd( PAUSED)? (\d+)/(\d+) (\d+:\d+) buf=(\d+) starved=(\w+)|pc (play|wait) buf=(\d+) starved=(\w+))"
                    r"(.*)$")
EVENTS = ("sd: ", "volume ", "PC stream", "no PC stream", "SPEAKER FAULT", "amp ", "re-init", "reset cause",
          "keys:", "bass shelf readback MISMATCH")


class Keys:
    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)

    def read(self):
        if not select.select([self.fd], [], [], 0)[0]:
            return []
        data = os.read(self.fd, 64).decode(errors="ignore")
        keys = []
        while data:
            for seq, key in ARROWS.items():
                if data.startswith(seq):
                    keys.append(key)
                    data = data[len(seq):]
                    break
            else:
                keys.append(data[0])
                data = data[1:]
        return keys

    def close(self):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)


class Console:
    """Splits the board output into text lines, dropping the binary flow messages."""

    def __init__(self):
        self.pending = bytearray()
        self.skip = 0
        self.line = bytearray()

    def feed(self, data):
        lines = []
        for b in data:
            if self.skip:
                self.skip -= 1
                continue
            if b == FLOW_TAG:
                self.skip = FLOW_LEN - 1
                continue
            if b == ord("\n"):
                lines.append(self.line.decode(errors="replace").rstrip("\r"))
                self.line.clear()
            elif len(self.line) < 300:
                self.line.append(b)
        return lines


class View:
    def __init__(self, verbose):
        self.verbose = verbose
        self.playlist = []
        self.in_playlist = False
        self.now = ""
        self.volume = "?"
        self.status = "waiting for the board..."

    def event(self, text):
        sys.stdout.write("\r\x1b[2K" + text + "\n")
        self.draw()

    def draw(self):
        width = shutil.get_terminal_size((120, 24)).columns
        sys.stdout.write("\r\x1b[2K" + self.status[:max(40, width - 1)])
        sys.stdout.flush()

    def line(self, text):
        m = STATUS.search(text)
        if m:
            (_, underruns, state, fault1, paused, idx, count, pos, buf, starved,
             pc_state, pc_buf, pc_starved, tail) = m.groups()
            health = "ok" if underruns == "00" and (starved or pc_starved) == "00" else \
                f"underruns {underruns} starved {starved or pc_starved}"
            amp = "amp ok" if state == "03" else f"amp state {state} fault1 {fault1}"
            if idx:
                head = f"{'|| ' if paused else '>  '}{idx}/{count} {pos}  {self.now}"
                info = f"buf {buf}/2047"
            else:
                head = f"PC stream ({pc_state})"
                info = f"buf {pc_buf}"
            extra = "  FAULT pin LOW" if "FAULT pin LOW" in tail else ""
            extra += "  SPEAKER FAULT" if "SPEAKER FAULT" in tail else ""
            self.status = f"{head}  |  vol {self.volume}  |  {info}  {health}  {amp}{extra}"
            self.draw()
            return
        if text.startswith("=== bonus_pcb"):
            self.playlist, self.now = [], ""
            self.event("-- board (re)started --")
            return
        if text.startswith("  DIG_VOL_CTRL"):
            raw = int(text.split("=")[1].strip(), 16)
            self.volume = "mute" if raw == 0xFF else f"{(0x30 - raw) / 2:+.1f} dB"
        if text.startswith("--- SD playlist"):
            self.in_playlist = True
        elif self.in_playlist:
            m = re.match(r"\s+(\d+)\. (.*)$", text)
            if m:
                self.playlist.append(text.strip())
            elif text.strip().endswith("tracks") or text.strip().startswith("no ") or "directory" in text:
                self.in_playlist = False
                self.event("playlist:" if self.playlist else "SD: " + text.strip())
                for entry in self.playlist:
                    self.event("  " + entry)
        m = re.match(r"sd: playing (\d+)/(\d+): (.*) \(\d+:\d+\)$", text)
        if m:
            self.now = m.group(3)
        m = re.match(r"volume (mute|[-+][\d.]+dB)", text)
        if m:
            self.volume = m.group(1).replace("dB", " dB")
        if self.verbose or text.startswith(EVENTS):
            self.event(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=500000)
    ap.add_argument("--verbose", action="store_true", help="print every console line (boot log...)")
    args = ap.parse_args()
    if not sys.stdin.isatty():
        sys.exit("needs a terminal (keys)")
    try:
        port = serial.Serial(args.port, args.baud, timeout=0)
    except serial.SerialException as e:
        sys.exit(f"cannot open {args.port}: {e} (another program on the port? picocom, stream.py...)")
    print(__doc__.split("Keys:")[1].split("Shows")[0].rstrip())
    console, view, keys = Console(), View(args.verbose), Keys()
    try:
        while True:
            for key in keys.read():
                if key == "q":
                    return
                if key in PASS:
                    port.write(key.encode())
            data = port.read(4096)
            if data:
                for text in console.feed(data):
                    view.line(text)
            else:
                time.sleep(0.01)
    except serial.SerialException as e:
        print(f"\nserial port lost: {e}")
    except KeyboardInterrupt:
        pass
    finally:
        keys.close()
        port.close()
        print()


if __name__ == "__main__":
    main()

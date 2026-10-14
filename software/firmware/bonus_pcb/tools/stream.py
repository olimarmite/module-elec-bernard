#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyserial>=3.5"]
# ///
"""Stream audio to the bonus_pcb board over the USB serial adapter.

The file is decoded by ffmpeg to mono at the board's I2S rate (41667 Hz),
as 8-bit mu-law (default, fits 500kbaud) or raw s16le (needs 1Mbaud and an
adapter that really does 1Mbaud, not a CP2102). It is sent at the pace the
board allows: the board
sends flow messages (0x02, free u16 LE, received u32 LE) mixed with its
console text, and we only send while (sent - received) < free.

  uv run tools/stream.py music.mp3
  uv run tools/stream.py --tone 440 --seconds 5
  uv run tools/stream.py music.mp3 --port /dev/ttyUSB5 --volume 0.5
  uv run tools/stream.py music.mp3 --db -20                       # start at -20 dB
  uv run tools/stream.py music.mp3 --format s16 --baud 1000000   # CH340 + s16 firmware

Keys while playing (mu-law only): + / - volume by 1 dB, m mute, q quit.
The volume is the TAS digital volume (0 dB = full scale), the board clamps
it to its speaker cap and prints the value it applied. A change is heard
after the board buffer (~0.2 s): the command travels with the audio.

The console text from the board is printed as it arrives.
"""
import argparse
import math
import os
import select
import struct
import subprocess
import sys
import termios
import time
import tty

import serial

FLOW_TAG = 0x02
FLOW_LEN = 7
ESCAPE = 0x7F       # mu-law "-0": command prefix, never sent as audio
VOLUME_0DB = 0x30   # TAS DIG_VOL raw, 0.5 dB per step, lower = louder
VOLUME_MUTE = 0xFF
CHUNK = 256  # bytes per write, keeps the USB adapter busy without big bursts


def speaker_filters(volume, highpass, limit):
    """Optional PC-side processing (the board's TAS DSP already does the
    speaker high-pass and the power cap):
    - extra high-pass, 24 dB/oct, off by default
    - limiter just under full scale: no clipping (clipped = square-ish waves,
      harsher on the speaker), on by default"""
    chain = [f"volume={volume}"]  # always at least one filter: ffmpeg -af needs one
    if highpass > 0:
        chain += [f"highpass=f={highpass}:poles=2"] * 2
    if limit:
        chain += ["alimiter=limit=0.89:attack=5:release=50:level=false"]
    return ",".join(chain)


def encode_args(fmt):
    return ["-f", "mulaw", "-acodec", "pcm_mulaw"] if fmt == "ulaw" else ["-f", "s16le"]


def decode(path, rate, volume, fmt, highpass, limit):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", path, "-af", speaker_filters(volume, highpass, limit),
           "-ac", "1", "-ar", str(rate), *encode_args(fmt), "-"]
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout


def ulaw_encode(x):
    """G.711 mu-law, same as ffmpeg pcm_mulaw (the board decodes the ITU table)."""
    sign = 0x80 if x < 0 else 0
    x = min(abs(x), 32635) + 0x84
    exponent = 7
    while exponent > 0 and not (x & (0x4000 >> (7 - exponent))):
        exponent -= 1
    mantissa = (x >> (exponent + 3)) & 0x0F
    return ~(sign | (exponent << 4) | mantissa) & 0xFF


def tone(freq, seconds, rate, volume, fmt):
    n = int(seconds * rate)
    amp = 32767 * volume
    samples = (int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(n))
    if fmt == "ulaw":
        return bytes(ulaw_encode(v) for v in samples)
    return b"".join(struct.pack("<h", v) for v in samples)


class Board:
    def __init__(self, port, baud):
        self.port, self.baud = port, baud
        self.ser = serial.Serial(port, baud, timeout=0)
        self.text = bytearray()
        self.pending = bytearray()
        self.free = None
        self.received = None
        self.base = None  # board's received counter when we started sending
        self.sent_at_base = 0  # our bytes sent at that point
        self.last_sent = 0
        self.restarts = 0  # board reboots seen: callers resend their volume
        self.last_flow = time.monotonic()  # when the board last reported (silent: rebooting)
    def _reconnect(self):
        """The adapter vanished or the port broke (USB cable, bad contact): wait for it to come
        back. Reopening resets the board (DTR), so this is handled like a board restart."""
        print(f"# serial port lost, waiting for {self.port}...", flush=True)
        try:
            self.ser.close()
        except (OSError, serial.SerialException):
            pass
        while True:
            time.sleep(0.5)
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=0)
                break
            except (OSError, serial.SerialException):
                continue
        self.pending.clear()
        self.text.clear()
        self.free, self.received = None, None
        self.restarts += 1
        print("# serial port back: resuming when the board is ready", flush=True)

    def write(self, data):
        try:
            self.ser.write(data)
        except (OSError, serial.SerialException):
            self._reconnect()

    def poll(self):
        try:
            data = self.ser.read(4096)
        except (OSError, serial.SerialException):
            self._reconnect()
            return
        if data:
            self.pending += data
        while self.pending:
            if self.pending[0] == FLOW_TAG:
                if len(self.pending) < FLOW_LEN:
                    break
                free, received = struct.unpack("<HI", bytes(self.pending[1:FLOW_LEN]))
                del self.pending[:FLOW_LEN]
                if self.base is None or self.received is None or received < self.received:
                    # first message, or the board rebooted (its counter restarted): count from here,
                    # whatever we sent before is lost
                    self.base, self.sent_at_base = received, self.last_sent
                self.free, self.received = free, received
                self.last_flow = time.monotonic()
                continue
            byte = self.pending.pop(0)
            if byte == ord("\n"):
                line = self.text.decode(errors="replace").rstrip("\r")
                print(line, flush=True)
                self.text.clear()
                if "=== bonus_pcb" in line and self.received is not None:
                    # the board is booting: stop sending until its first flow message
                    self.free, self.received = None, None
                    self.restarts += 1
                    print("# board restarted: resuming when it is ready", flush=True)
            else:
                self.text.append(byte)

    def allowed(self, sent):
        self.last_sent = sent
        if self.free is None:
            return 0
        in_flight = (sent - self.sent_at_base) - (self.received - self.base)
        return max(0, self.free - in_flight)


def volume_command(db, muted):
    raw = VOLUME_MUTE if muted else max(0, min(0xFE, VOLUME_0DB - round(db * 2)))
    return bytes([ESCAPE, raw])


class Keys:
    """Single key presses from the terminal, without Enter (if stdin is a tty)."""

    def __init__(self):
        self.fd = sys.stdin.fileno() if sys.stdin.isatty() else None
        if self.fd is not None:
            self.saved = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)

    def read(self):
        if self.fd is None or not select.select([self.fd], [], [], 0)[0]:
            return ""
        return os.read(self.fd, 16).decode(errors="ignore")

    def close(self):
        if self.fd is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="any audio file ffmpeg can read")
    ap.add_argument("--port", default="/dev/ttyUSB5")
    ap.add_argument("--baud", type=int, default=500000)
    ap.add_argument("--format", choices=["ulaw", "s16"], default="ulaw", help="must match the firmware STREAM_FORMAT")
    ap.add_argument("--rate", type=int, default=41667, help="board I2S rate (UBRR 5 = 41667)")
    ap.add_argument("--volume", type=float, default=1.0, help="PC-side gain applied before sending (0..1)")
    ap.add_argument("--db", type=float, default=-8.0, help="TAS volume at start in dB (0 = full scale, board clamps it)")
    ap.add_argument("--highpass", type=float, default=0,
                    help="extra PC-side high-pass in Hz, 24 dB/oct (0 = off, default: the TAS DSP already does it)")
    ap.add_argument("--no-limit", action="store_true", help="disable the anti-clipping limiter")
    ap.add_argument("--tone", type=float, help="send a sine at this frequency instead of a file (no filters)")
    ap.add_argument("--seconds", type=float, default=5.0, help="length of --tone")
    args = ap.parse_args()

    if args.tone:
        audio = tone(args.tone, args.seconds, args.rate, args.volume, args.format)
    elif args.file:
        audio = decode(args.file, args.rate, args.volume, args.format, args.highpass, not args.no_limit)
    else:
        ap.error("give a file or --tone")

    commands = args.format == "ulaw"
    if commands:
        audio = audio.replace(bytes([ESCAPE]), b"\xff")  # both are silence, keep 0x7F for commands

    board = Board(args.port, args.baud)
    keys = Keys()
    total = len(audio)
    bytes_per_sample = 1 if args.format == "ulaw" else 2
    need = args.rate * bytes_per_sample
    print(f"# {total} bytes, {total / need:.1f} s of {args.format} audio, waiting for the board...", flush=True)
    if commands and keys.fd is not None:
        print("# keys: + / - volume, m mute, q quit", flush=True)

    db, muted = args.db, False
    pending = bytearray(volume_command(db, muted) if commands else b"")
    restarts_seen = 0
    pos = 0   # audio bytes sent
    sent = 0  # all bytes sent (audio + commands), for the flow control
    start = None
    last_report = time.monotonic()
    try:
        while pos < total:
            board.poll()
            if board.restarts != restarts_seen and commands:
                restarts_seen = board.restarts
                pending = bytearray(volume_command(db, muted))  # the board came back at its default volume
            for key in keys.read():
                if key == "q":
                    raise KeyboardInterrupt
                if not commands:
                    continue
                if key in "+=":
                    db, muted = min(db + 1, 24.0), False
                elif key in "-_":
                    db, muted = max(db - 1, -100.0), False
                elif key == "m":
                    muted = not muted
                else:
                    continue
                pending += volume_command(db, muted)
                print(f"# asking {'mute' if muted else f'{db:+.1f} dB'}", flush=True)
            room = board.allowed(sent)
            if pending and room >= len(pending):
                board.write(pending)
                sent += len(pending)
                room -= len(pending)
                pending.clear()
            n = min(room, CHUNK, total - pos)
            if n > 0:
                board.write(audio[pos:pos + n])
                pos += n
                sent += n
                if start is None:
                    start = time.monotonic()
            else:
                time.sleep(0.0005)
            if time.monotonic() - last_report > 10 and start:
                rate = pos / (time.monotonic() - start)
                print(f"# sent {pos * 100 // total}% ({rate / 1000:.1f} kB/s, need {need / 1000:.1f})",
                      flush=True)
                last_report = time.monotonic()
        # let the board play what it has buffered, keep showing its console
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            board.poll()
            time.sleep(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        keys.close()
        board.ser.close()
    print(f"# done, sent {pos} audio bytes", flush=True)


if __name__ == "__main__":
    sys.exit(main())

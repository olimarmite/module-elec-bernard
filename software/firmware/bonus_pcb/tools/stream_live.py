#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyserial>=3.5"]
# ///
"""Stream what the PC is playing, live, to the bonus_pcb board.

Captures a PulseAudio/PipeWire source with ffmpeg, converts it to mu-law
mono at the board's rate and sends it with the same flow control and keys
as tools/stream.py (+ / - volume, m mute, q quit).

  uv run tools/stream_live.py                          # what the default output plays
  uv run tools/stream_live.py --virtual-sink           # a "Bernard" output: only apps sent there play on the board
  uv run tools/stream_live.py --source <name>          # any source (pactl list short sources)
  uv run tools/stream_live.py --latency-ms 200 --db -15

Live specifics:
- latency: the board starts playing at half its buffer (~100 ms); the script
  keeps the board buffer just above that instead of filling it, so sound
  follows the PC closely (--latency-ms).
- clock drift: the PC sound card and the board crystal differ slightly; if
  audio piles up here beyond the latency target, the oldest bytes are
  dropped (counted in the status line). If the board runs dry it plays
  silence until it has half a buffer again.
"""
import argparse
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stream import ESCAPE, Board, Keys, speaker_filters, volume_command  # noqa: E402

BOARD_BUF = 8192         # firmware STREAM_BUF_SIZE
BOARD_MARGIN = 16        # firmware FREE_MARGIN
BOARD_PREBUFFER = BOARD_BUF // 2
VIRTUAL_SINK = "bernard"


def pactl(*args):
    return subprocess.run(["pactl", *args], check=True, capture_output=True, text=True).stdout.strip()


class Capture:
    """ffmpeg reading a pulse source, mu-law bytes collected by a thread."""

    def __init__(self, source, rate, volume, limit):
        cmd = ["ffmpeg", "-loglevel", "error", "-f", "pulse", "-fragment_size", "1024", "-i", source,
               "-af", speaker_filters(volume, 0, limit), "-ac", "1", "-ar", str(rate),
               "-f", "mulaw", "-acodec", "pcm_mulaw", "-flush_packets", "1", "-"]
        # own session: Ctrl-C / q stop the script, which then stops ffmpeg quietly
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        self.lock = threading.Lock()
        self.data = bytearray()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        fd = self.proc.stdout.fileno()
        while True:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            chunk = chunk.replace(bytes([ESCAPE]), b"\xff")  # both are silence, 0x7F is for commands
            with self.lock:
                self.data += chunk

    def take(self, n):
        with self.lock:
            out = bytes(self.data[:n])
            del self.data[:n]
            return out

    def drop_to(self, keep):
        """Drop the oldest bytes so that at most `keep` remain. Returns how many were dropped."""
        with self.lock:
            extra = len(self.data) - keep
            if extra > 0:
                del self.data[:extra]
                return extra
            return 0

    def pending(self):
        with self.lock:
            return len(self.data)

    def close(self):
        self.proc.terminate()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=500000)
    ap.add_argument("--rate", type=int, default=41667, help="board I2S rate (UBRR 5 = 41667)")
    ap.add_argument("--source", help="pulse source to capture (default: monitor of the default output)")
    ap.add_argument("--virtual-sink", action="store_true",
                    help=f'create a "{VIRTUAL_SINK}" output and capture it (removed on exit)')
    ap.add_argument("--latency-ms", type=float, default=150,
                    help="audio kept ahead of the board (board buffer + here); >= ~110 ms, the board starts at half buffer")
    ap.add_argument("--volume", type=float, default=1.0, help="PC-side gain (0..1)")
    ap.add_argument("--no-limit", action="store_true", help="disable the anti-clipping limiter")
    ap.add_argument("--db", type=float, default=-8.0, help="TAS volume at start in dB (board clamps it)")
    args = ap.parse_args()

    module = None
    if args.virtual_sink:
        module = pactl("load-module", "module-null-sink", f"sink_name={VIRTUAL_SINK}",
                       f"sink_properties=device.description=Bernard_TAS5805M")
        source = f"{VIRTUAL_SINK}.monitor"
        print(f'# virtual output "Bernard_TAS5805M" created: pick it as the output of an app '
              f'(or the default output) in the sound settings', flush=True)
    else:
        source = args.source or pactl("get-default-sink") + ".monitor"
    # pulse silently falls back to the default source (the microphone) on an unknown name
    sources = [line.split("\t")[1] for line in pactl("list", "short", "sources").splitlines() if "\t" in line]
    if source not in sources:
        if module:
            pactl("unload-module", module)
        sys.exit(f"unknown source {source!r}; available:\n  " + "\n  ".join(sources))
    print(f"# capturing {source}", flush=True)

    target = max(int(args.latency_ms / 1000 * args.rate), BOARD_PREBUFFER + 512)  # bytes = samples (mu-law)
    board = Board(args.port, args.baud)
    keys = Keys()
    capture = Capture(source, args.rate, args.volume, not args.no_limit)
    if keys.fd is not None:
        print("# keys: + / - volume, m mute, q quit", flush=True)

    db, muted = args.db, False
    pending = bytearray(volume_command(db, muted))
    restarts_seen = 0
    sent = 0
    dropped_start = 0  # audio captured while the board booted and playback settled (first 5 s)
    dropped_gap = 0    # audio captured while the board was silent (rebooting)
    dropped = 0        # otherwise: clock drift
    settled_at = None
    last_report = time.monotonic()
    try:
        while True:
            board.poll()
            if board.restarts != restarts_seen:
                restarts_seen = board.restarts
                pending = bytearray(volume_command(db, muted))  # the board came back at its default volume
                settled_at = None  # count the reboot gap as a start, not as drift
            for key in keys.read():
                if key == "q":
                    raise KeyboardInterrupt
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
            if capture.proc.poll() is not None:
                err = capture.proc.stderr.read().decode(errors="replace").strip()
                sys.exit(f"ffmpeg capture stopped (wrong --source ?): {err}")

            room = board.allowed(sent)
            if board.free is not None:
                # bytes already ahead of the board's playback: its buffer + what is in flight
                board_fill = BOARD_BUF - BOARD_MARGIN - board.free
                in_flight = (sent - board.sent_at_base) - (board.received - board.base)
                ahead = board_fill + in_flight
                room = min(room, max(0, target - ahead))
                # here we only keep what the board will soon need: older audio is dropped (clock drift)
                # 100 ms of slack: arrival jitter (ffmpeg fragments, flow messages every 512 bytes)
                # must not cost audio, only a real drift should
                n = capture.drop_to(max(target - ahead, 0) + args.rate // 10)
                if settled_at is None:
                    settled_at = time.monotonic() + 5  # boot + half-buffer prefill
                if time.monotonic() - board.last_flow > 0.15:  # playing, the board reports every ~12 ms
                    dropped_gap += n
                elif time.monotonic() < settled_at:
                    dropped_start += n
                else:
                    dropped += n
            if pending and room >= len(pending):
                board.write(pending)
                sent += len(pending)
                room -= len(pending)
                pending.clear()
            chunk = capture.take(min(room, 512)) if room > 0 else b""
            if chunk:
                board.write(chunk)
                sent += len(chunk)
            else:
                time.sleep(0.002)
            if time.monotonic() - last_report > 10:
                print(f"# live: {sent / 1000:.0f} kB sent, {dropped} bytes dropped for clock drift "
                      f"({dropped_start} skipped at start, {dropped_gap} while the board was silent), "
                      f"{capture.pending()} bytes waiting here", flush=True)
                last_report = time.monotonic()
    except KeyboardInterrupt:
        pass
    finally:
        keys.close()
        capture.close()
        board.ser.close()
        if module:
            pactl("unload-module", module)
            print(f'# virtual output "Bernard_TAS5805M" removed', flush=True)
    print(f"# done, {sent} bytes sent", flush=True)


if __name__ == "__main__":
    sys.exit(main())

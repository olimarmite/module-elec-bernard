"""Talk to the main_pcb UART API (see firmware/main_pcb/srcs/services/api/api_uart.c).

Host -> device:
    'p'                       ping, device answers "PONG\\n\\r"
    'e' <bytes...> EOT        echo mode (device never leaves it until reset)
    'm' <payload>             media update, payload = api_media_update_t (exactly 133 bytes,
                              no terminator; the board gives up after PAYLOAD_TIMEOUT ms of silence)

Device -> host:
    ACK (0x06)                sent for every byte the board reads: the script keeps at most
                              --window bytes unacknowledged, so it waits during lag spikes
                              instead of overrunning the 2-byte UART buffer
    plain text lines ("DEBUG:...", "ERROR:...", "PONG", media_state_print, ...)
    STX <type> <payload> ETX  client commands: 'p' = play/pause, 'n' = next, 'b' = previous,
                              'v' <u8 volume> = volume

examples:
    bernard main                                  interactive shell
    bernard main ping
    bernard main media "Bohemian Rhapsody" Queen --position 0:42 --duration 5:54
    bernard main monitor
    bernard main --json monitor                 one JSON log event per line, for the UI
    bernard main mpris                            mirror Spotify/Firefox/mpv... on the board
    bernard main players                          list MPRIS players
    bernard main -v mpris                         verbose: why updates are sent, response times
    bernard main -d mpris                         debug: everything, including raw bytes
    bernard main radar                            live view of the LD2450 mmWave targets
    bernard main radar --record mmwave.log        same, and save the board's lines
    bernard main radar --replay mmwave.log        replay a saved log (no board needed)

Requires pyserial: pip install pyserial
"""

import argparse
import collections
import errno
import itertools
import math
import os
import queue
import re
import select
import shlex
import shutil
import struct
import sys
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path

import serial
from serial.tools import list_ports

from bernard.events import Emitter

try:
    import readline
except ImportError:  # Windows
    readline = None

STX = 0x02
ETX = 0x03
EOT = 0x04
ACK = 0x06

# api_media_update_t on AVR: no padding, little endian
#   char title[64]; char artist[64]; uint8_t status; uint16_t position; uint16_t duration;
MEDIA_UPDATE_FORMAT = "<64s64sBHH"
MEDIA_UPDATE_SIZE = struct.calcsize(MEDIA_UPDATE_FORMAT)  # 133
MEDIA_STRING_SIZE = 64

MEDIA_STATUS = {"none": 0, "playing": 1, "stopped": 2}
# The robot's own music (the bonus board's SD card), as the main board forwards it
# while it is the active source: the same api_media_update_t, frame 'l'
LOCAL_STATUS = {0: "none", 1: "playing", 2: "paused"}
ROBOT_STALE = 3.0  # s without an 'l' frame: the robot shows another source again
# PC -> main: the robot's SD card player, whatever source the robot shows (server_command_type_t)
ROBOT_CONTROLS = {"playpause": b"P", "next": b"N", "prev": b"B"}

# Client command type -> payload size (see client_command_type_t)
CLIENT_COMMANDS = {
    ord("p"): ("PAUSE", 0),
    ord("n"): ("NEXT", 0),
    ord("b"): ("PREVIOUS", 0),
    ord("v"): ("VOLUME", 1),
    ord("l"): ("LOCAL_STATE", MEDIA_UPDATE_SIZE),  # the robot plays its SD card: api_media_update_t
}

# Payload-less client commands -> (MPRIS method, label)
MPRIS_ACTIONS = {
    "PAUSE": ("PlayPause", "play/pause"),
    "NEXT": ("Next", "next"),
    "PREVIOUS": ("Previous", "previous"),
}

HISTORY_FILE = Path.home() / ".media_api_history"

# Give up on a half-received STX frame after this many seconds
FRAME_TIMEOUT = 0.5
# After a failed send in mpris mode, wait for the board to drop the incomplete
# message (firmware PAYLOAD_TIMEOUT, 500 ms) before resending
RESEND_DELAY = 1.0
# ACKs slower than this are reported in debug mode (lag spike on the board)
SLOW_ACK = 0.010
# Print text received without a trailing newline after this many quiet seconds
PARTIAL_LINE_TIMEOUT = 0.2


# ---- Output


class Console:
    """Thread-safe printing that keeps the shell prompt intact when the
    board talks while the user is typing."""

    def __init__(self):
        enabled = sys.stdout.isatty() and "NO_COLOR" not in os.environ
        self.colors = enabled
        self.prompt = None  # set while the shell waits for input
        self.verbosity = 0  # 1 = -v: one line per event, 2 = -d: everything incl. raw bytes
        self.sink = None  # when set, receives every line instead of stdout (full screen views)
        self.out = sys.stdout  # stderr in --json mode: stdout carries only JSON events
        self._start = time.monotonic()
        self._lock = threading.Lock()

    def color(self, text, code):
        return f"\033[{code}m{text}\033[0m" if self.colors else text

    def print(self, text):
        with self._lock:
            if self.sink is not None:
                self.sink(text)
            elif self.prompt is not None and readline is not None:
                buffer = readline.get_line_buffer()
                self.out.write(f"\r\033[K{text}\n{self.prompt}{buffer}")
            else:
                self.out.write(text + "\n")
            self.out.flush()

    def sent(self, text):
        self.print(self.color(f"→ {text}", "2"))

    def received(self, text):
        if text.startswith("ERROR:"):
            text = self.color(text, "31")
        elif text.startswith("DEBUG:"):
            text = self.color(text, "2")
        self.print(f"{self.color('←', '36')} {text}")

    def frame(self, text):
        self.print(f"{self.color('←', '36')} {self.color(text, '35;1')}")

    def info(self, text):
        self.print(self.color(text, "2"))

    def warn(self, text):
        self.print(self.color(f"warning: {text}", "33"))

    def error(self, text):
        self.print(self.color(f"error: {text}", "31;1"))

    def _timestamped(self, text, code):
        elapsed = time.monotonic() - self._start
        self.print(self.color(f"[{elapsed:8.3f}] {text}", code))

    def verbose(self, text):
        """-v: events worth a line (why something is sent, timings, lag spikes)."""
        if self.verbosity >= 1:
            self._timestamped(text, "34")

    def debug(self, text):
        """-d: low-level details (waits, polls, throttling decisions)."""
        if self.verbosity >= 2:
            self._timestamped(text, "2;34")

    def debug_bytes(self, label, data):
        if self.verbosity >= 2:
            self.debug(f"{label} {len(data)} byte{'s' if len(data) > 1 else ''}:\n{hexdump(data)}")


def hexdump(data, width=16):
    lines = []
    for offset in range(0, len(data), width):
        chunk = data[offset:offset + width]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"    {offset:04x}  {hex_part:<{width * 3 - 1}}  |{text}|")
    return "\n".join(lines)


console = Console()

json_events = None  # set by main() in --json mode: what the boards say becomes log events


class CliError(Exception):
    pass


def classify_line(text):
    """One line from the main board, as a log event: (source, level, text).
    BONUS: lines come from the bonus board through the main (bonus_api.c),
    DEBUG: / ERROR: are the main's own prefixes (api_uart.c)."""
    if text.startswith("BONUS:"):
        return "bonus", "info", text[len("BONUS:"):]
    if text.startswith("DEBUG:"):
        return "main", "debug", text[len("DEBUG:"):]
    if text.startswith("ERROR:"):
        return "main", "error", text[len("ERROR:"):]
    return "main", "info", text


def card_event(text):
    """The main's SD card lines (media.c), as a card state event: inserted or not."""
    if text == "bonus: SD card inserted":
        return True
    if text == "bonus: SD card removed":
        return False
    return None


# ---- Device


def open_serial(port, baudrate):
    try:
        return serial.Serial(port, baudrate, timeout=0.1)
    except termios_error() as error:
        # pyserial 3.5 fails on Linux for rates without a Bxxx constant
        # (250000 has none): open at a standard rate, then set the exact rate
        # with termios2 / BOTHER like `stty` does
        if not sys.platform.startswith("linux") or error.args[0] != errno.EINVAL:
            raise
    console.verbose(f"{baudrate} baud is non-standard, setting it with termios2")
    port_handle = serial.Serial(port, 9600, timeout=0.1)
    set_custom_baudrate(port_handle.fd, baudrate)
    return port_handle


def termios_error():
    try:
        import termios
        return termios.error
    except ImportError:  # Windows
        return ()


def set_custom_baudrate(fd, baudrate):
    import array
    import fcntl
    tcgets2, tcsets2 = 0x802C542A, 0x402C542B   # struct termios2 ioctls (asm-generic)
    bother, cbaud = 0o010000, 0o010017
    attrs = array.array("i", [0] * 64)
    fcntl.ioctl(fd, tcgets2, attrs)
    attrs[2] = (attrs[2] & ~cbaud) | bother     # c_cflag
    attrs[9] = attrs[10] = baudrate             # c_ispeed, c_ospeed
    fcntl.ioctl(fd, tcsets2, attrs)


class Device:
    def __init__(self, port, baudrate, byte_delay, window=2, ack_timeout=0.5):
        try:
            self.serial = open_serial(port, baudrate)
        except serial.SerialException as error:
            hint = ""
            if isinstance(error.__context__, PermissionError) or "Permission" in str(error):
                hint = " (add yourself to the dialout group: sudo usermod -aG dialout $USER)"
            elif "busy" in str(error).lower():
                hint = " (port already used by another program?)"
            raise CliError(f"cannot open {port}: {error.strerror or error}{hint}") from None
        console.verbose(f"opened {port} at {baudrate} baud")
        self.port = port
        self.baudrate = baudrate  # self.serial.baudrate is wrong after set_custom_baudrate
        # The firmware polls the RX register from its main loop with no buffer
        # and ACKs every byte it reads. Keep at most `window` bytes in flight
        # (the ATmega UART buffers 2), so a slow loop makes us wait instead of
        # losing bytes. A false ACK (corrupted byte) would overrun it: at the
        # old 111111 baud (3.5% error) window 2 lost a byte in ~1/3 of the
        # media updates, at an exact 250000 it lost none in 20/20.
        # Without ACKs, fall back to pacing bytes by `byte_delay`.
        self.byte_delay = byte_delay
        self.window = window
        self.ack_timeout = ack_timeout
        self.ack_mode = None  # None until the first write tells whether the board ACKs
        self._acks = 0
        self._ack_condition = threading.Condition()
        self.connected = True
        self.last_rx = time.monotonic()
        self._ping_time = None
        # Called from the reader thread with (name, payload) for each client frame
        self.on_frame = None
        # Called from the reader thread with each text line, returns True to hide it
        self.on_line = None
        self._rx = collections.deque()  # received bytes not parsed yet
        self._last_volume_frame = None
        self.robot_state = None  # the last 'l' frame, decoded (decode_local_state)
        self.robot_time = 0.0
        self.robot_seq = 0  # +1 per 'l' frame: the loops see new states without a callback
        self._garbage = 0  # received bytes > 0x7F
        self._running = True
        self._started = threading.Event()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def close(self):
        self._running = False
        self._reader.join()
        self.serial.close()

    def wait_boot(self, timeout):
        # Opening the port toggles DTR, which resets the board: anything sent
        # before the firmware prints "Started !" is eaten by the bootloader.
        console.info(f"connected to {self.port}, waiting for the board to boot...")
        console.debug(f'waiting up to {timeout:g}s for "Started !"')
        start = time.monotonic()
        if not self._started.wait(timeout):
            if self._garbage:
                console.warn(f'no "Started !" but unreadable bytes received: wrong baud rate? '
                             f'(using {self.baudrate}, the firmware sets BAUD in lib/includes/uart.h, '
                             f'change it with -b)')
            else:
                console.warn('no "Started !" from the board, sending anyway')
        else:
            console.verbose(f"board booted after {(time.monotonic() - start) * 1000:.0f} ms")

    def reset(self, boot_timeout):
        self._started.clear()
        console.verbose("toggling DTR to reset the board")
        self.serial.dtr = False
        time.sleep(0.1)
        self.serial.dtr = True
        self.wait_boot(boot_timeout)

    def wait_idle(self, max_wait, idle=0.3):
        """Return once the board has been silent for `idle` seconds."""
        console.debug(f"waiting for the board to be silent for {idle:g}s (max {max_wait:g}s)")
        start = time.monotonic()
        while time.monotonic() - start < max_wait and self.connected:
            now = time.monotonic()
            if now - start >= idle and now - self.last_rx >= idle:
                console.debug(f"board silent, done waiting after {(now - start) * 1000:.0f} ms")
                return
            time.sleep(0.05)
        console.debug(f"board still talking after {max_wait:g}s, stop waiting")

    def write(self, data, quiet=False):
        """Send bytes, paced by the board's ACKs. Returns the per-byte round
        trip times in seconds (empty without ACKs). `quiet` moves the timing
        summary to debug output."""
        if not self.connected:
            raise CliError("board disconnected")
        console.debug_bytes("TX", data)
        start = time.monotonic()
        with self._ack_condition:
            first_ack = self._acks  # ACKs before this write don't count
        in_flight = collections.deque()  # send time of each unacknowledged byte
        rtts = []

        def wait_ack():
            index = len(rtts) + 1
            with self._ack_condition:
                acked = self._ack_condition.wait_for(
                    lambda: self._acks - first_ack > len(rtts) or not self.connected, self.ack_timeout)
            if not self.connected:
                raise CliError("board disconnected")
            if acked:
                if self.ack_mode is None:
                    console.verbose("board ACKs every byte, using ACK flow control")
                self.ack_mode = True
                rtt = time.monotonic() - in_flight.popleft()
                rtts.append(rtt)
                if rtt > SLOW_ACK:
                    console.debug(f"byte {index}/{len(data)} acked after {rtt * 1000:.0f} ms (board busy)")
                return True
            if self.ack_mode is None:
                console.warn(f"no ACK from the board after {self.ack_timeout:g}s, "
                             f"old firmware? falling back to {self.byte_delay * 1000:g} ms between bytes")
                self.ack_mode = False
                return False
            raise CliError(f"byte {index}/{len(data)} not acknowledged after {self.ack_timeout:g}s "
                           "(byte lost or board stuck)")

        try:
            for byte in data:
                if self.ack_mode is not False:
                    while len(in_flight) >= self.window and self.ack_mode is not False:
                        wait_ack()
                self.serial.write(bytes([byte]))
                self.serial.flush()
                if self.ack_mode is False:
                    time.sleep(self.byte_delay)
                else:
                    in_flight.append(time.monotonic())
            while in_flight and self.ack_mode is not False:
                wait_ack()
        except serial.SerialException as error:
            self.connected = False
            raise CliError(f"write failed: {error}") from None
        elapsed = time.monotonic() - start
        if rtts:
            slow = sum(rtt > SLOW_ACK for rtt in rtts)
            (console.verbose if quiet else console.info)(
                f"  {len(data)} byte{'s' if len(data) > 1 else ''} acked in {elapsed * 1000:.0f} ms, "
                f"response time {format_rtts(rtts)}"
                + (f", {slow} lag spike{'s' if slow > 1 else ''} (> {SLOW_ACK * 1000:.0f} ms)" if slow else ""))
        else:
            console.verbose(f"TX done in {elapsed * 1000:.0f} ms")
        return rtts

    # ---- Commands

    def ping(self):
        console.sent("ping")
        self._ping_time = time.monotonic()
        self.write(b"p")

    def echo(self, text):
        payload = text.encode()
        if EOT in payload:
            raise CliError("echo text must not contain EOT (0x04)")
        console.sent(f"echo {text!r}")
        self.write(b"e" + payload + bytes([EOT]))

    def media_update(self, title, artist, status, position, duration, quiet=False, reason=None):
        """`quiet` only logs the update with -v (periodic position updates);
        `reason` is appended to the log line."""
        position = check_uint16(position, "position")
        duration = check_uint16(duration, "duration")
        title, artist = to_ascii(title), to_ascii(artist)
        payload = struct.pack(
            MEDIA_UPDATE_FORMAT,
            encode_str(title, "title"),
            encode_str(artist, "artist"),
            status,
            position,
            duration,
        )
        assert len(payload) == MEDIA_UPDATE_SIZE
        status_name = next((k for k, v in MEDIA_STATUS.items() if v == status), str(status))
        line = f"media {title!r} by {artist!r} [{status_name} {format_time(position)}/{format_time(duration)}]"
        if reason and (quiet or console.verbosity >= 1):
            line += f" ({reason})"
        if quiet:
            console.verbose("→ " + line)
        else:
            console.sent(line)
        self.write(b"m" + payload, quiet=quiet)

    # ---- Reception

    def _read_loop(self):
        line = bytearray()
        try:
            while self._running:
                # Show text the board printed without a newline once it goes quiet
                byte = self._next_byte(timeout=PARTIAL_LINE_TIMEOUT if line else None)
                if byte is None:
                    text = line.decode(errors="replace")
                    if json_events is not None:
                        json_events.log(text, source="main")
                    else:
                        console.received(text + console.color(" (no newline)", "2"))
                    line.clear()
                elif byte == ACK:
                    with self._ack_condition:
                        self._acks += 1
                        self._ack_condition.notify_all()
                elif byte == STX:
                    self._read_frame()
                elif byte in (ord("\n"), ord("\r")):
                    if line:
                        self._on_line(line.decode(errors="replace"))
                        line.clear()
                else:
                    line.append(byte)
        except (serial.SerialException, OSError, TypeError):
            # pyserial raises TypeError when the port vanishes mid-read
            if self._running:
                self.connected = False
                if json_events is not None:
                    json_events.error("the board disconnected", "is the cable still plugged in?")
                else:
                    console.error("board disconnected")

    def _on_line(self, text):
        if text.startswith("Started"):
            self._started.set()
        if self.on_line is not None and self.on_line(text):
            return
        if json_events is not None:
            source, level, event_text = classify_line(text)
            json_events.log(event_text, level=level, source=source)
            inserted = card_event(text)
            if inserted is not None:
                json_events.state("card", "SD card inserted" if inserted else "SD card removed",
                                 inserted=inserted)
            return
        if text == "PONG" and self._ping_time is not None:
            elapsed = (time.monotonic() - self._ping_time) * 1000
            self._ping_time = None
            text += console.color(f" ({elapsed:.0f} ms)", "2")
        console.received(text)

    def _read_frame(self):
        console.debug("STX received, waiting for the frame type")
        frame_type = self._next_byte("the frame type after STX", FRAME_TIMEOUT)
        if frame_type is None:
            console.warn("STX without frame type, ignored")
            return
        name, size = CLIENT_COMMANDS.get(frame_type, (None, None))
        if name is None:
            # Probably a stray 0x02 (e.g. the board echoing binary data):
            # treat the next byte as normal data instead of swallowing the stream
            console.warn(f"STX followed by unknown frame type {frame_type:#04x}, ignored")
            self._rx.appendleft(frame_type)
            return
        payload = bytearray()
        for index in range(size):
            byte = self._next_byte(f"{name} payload byte {index + 1}/{size}", FRAME_TIMEOUT)
            if byte is None:
                console.warn(f"{name} frame incomplete, ignored")
                return
            payload.append(byte)
        end = self._next_byte(f"ETX of the {name} frame", FRAME_TIMEOUT)
        if end != ETX:
            console.warn(f"{name} frame missing ETX (got {'nothing' if end is None else f'{end:#04x}'})")
        if name == "LOCAL_STATE":
            self._on_robot_state(bytes(payload))
            return  # not a button: nothing for the PC player
        if name == "VOLUME":
            # The board may resend the potentiometer value every loop, with ADC
            # noise: raw frames only with -v (changes) / -d (all); the volume
            # actually applied is printed by relay_frame
            if payload[0] != self._last_volume_frame:
                if console.verbosity >= 1:
                    console.frame(f"[VOLUME {payload[0]}]")
            else:
                console.debug(f"[VOLUME {payload[0]}] (unchanged)")
            self._last_volume_frame = payload[0]
        else:
            console.frame(f"[{name}]")
        if self.on_frame is not None:
            self.on_frame(name, bytes(payload))

    def _on_robot_state(self, payload):
        """The robot plays its SD card (sent every second while it is the active source)."""
        state = decode_local_state(payload)
        previous = self.robot_state
        self.robot_state, self.robot_time = state, time.monotonic()
        self.robot_seq += 1
        if json_events is not None:
            json_events.state("robot", f"{state['status']} {state['artist']} - {state['title']}",
                              source="sd", **state)
        elif previous is None or (previous["status"], previous["title"]) != (state["status"], state["title"]):
            console.info(f"Bernard's SD card: {state['status']} {state['artist']} - {state['title']}")

    def robot_control(self, action):
        """The robot's SD card player: playpause | next | prev (the main board decides play or
        pause from the bonus board's state)."""
        self.write(ROBOT_CONTROLS[action], quiet=True)

    def robot_playing(self):
        state = self.robot_state
        return bool(state) and state["status"] == "playing" and time.monotonic() - self.robot_time <= ROBOT_STALE

    def robot_stale_check(self):
        """No 'l' frame for a while: the main board shows another source (the PC)."""
        state = self.robot_state
        if state and state["status"] != "none" and time.monotonic() - self.robot_time > ROBOT_STALE:
            self.robot_state = dict(state, status="none")
            if json_events is not None:
                json_events.state("robot", "the robot shows another source", source="sd", **self.robot_state)
            else:
                console.info("Bernard's SD card: no longer shown")
        return self.robot_state

    def _next_byte(self, waiting_for=None, timeout=None):
        """Next received byte, or None after `timeout` seconds."""
        start = last_report = time.monotonic()
        while self._running:
            if self._rx:
                return self._rx.popleft()
            chunk = self.serial.read(max(1, self.serial.in_waiting))
            if chunk:
                # Group what arrives together so the debug dump stays readable
                time.sleep(0.002)
                chunk += self.serial.read(self.serial.in_waiting)
                self.last_rx = time.monotonic()
                console.debug_bytes("RX", chunk)
                # Bytes above 0x7F never come from the firmware: a sign of a baud rate mismatch
                self._garbage += sum(b > 0x7F for b in chunk)
                self._rx.extend(chunk)
                continue
            now = time.monotonic()
            if timeout is not None and now - start >= timeout:
                if waiting_for:
                    console.verbose(f"gave up waiting for {waiting_for} after {timeout:g}s")
                return None
            if waiting_for and now - last_report >= 1.0:
                console.verbose(f"still waiting for {waiting_for} ({now - start:.1f}s)")
                last_report = now
        raise OSError("closed")


# ---- Value helpers


# Characters NFKD doesn't decompose into ASCII
ASCII_REPLACEMENTS = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'", "\u00b4": "'", "`": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"', "\u00ab": '"', "\u00bb": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u2026": "...", "\u2022": "*", "\u00b7": "-", "\u00d7": "x", "\u00f7": "/",
    "\u0153": "oe", "\u0152": "OE", "\u00e6": "ae", "\u00c6": "AE", "\u00df": "ss", "\u1e9e": "SS",
    "\u00f8": "o", "\u00d8": "O", "\u0142": "l", "\u0141": "L", "\u0111": "d", "\u0110": "D",
    "\u00f0": "d", "\u00d0": "D", "\u00fe": "th", "\u00de": "TH", "\u0131": "i",
    "\u20ac": "EUR", "\u00a3": "GBP", "\u00a9": "(c)", "\u00ae": "(R)", "\u2122": "TM", "\u00b0": "deg",
})
_warned_truncations = set()


def decode_local_state(payload):
    """'l' frame payload (api_media_update_t) -> {status, title, artist, position, duration}."""
    title, artist, status, position, duration = struct.unpack(MEDIA_UPDATE_FORMAT, payload)
    return {"status": LOCAL_STATUS.get(status, "none"), "title": _c_string(title), "artist": _c_string(artist),
            "position": position, "duration": duration}


def _c_string(field):
    return field.split(b"\0")[0].decode("ascii", "replace")


def to_ascii(text):
    """Printable ASCII only (0x20-0x7E): the board's font is font[ch - 0x20]
    with 95 glyphs, anything else reads outside of it."""
    # é -> e + combining accent, then drop the accent
    decomposed = unicodedata.normalize("NFKD", text.translate(ASCII_REPLACEMENTS))
    kept = "".join(c if 0x20 <= ord(c) <= 0x7E else " " if c.isspace() else "" for c in decomposed)
    ascii_text = " ".join(kept.split())  # collapse the spaces left by removed characters
    # Fully non-Latin titles (e.g. Japanese) would show nothing at all
    return ascii_text or ("?" if text.strip() else "")


def encode_str(value, name):
    data = value.encode("ascii")
    if len(data) >= MEDIA_STRING_SIZE:
        data = data[: MEDIA_STRING_SIZE - 1]
        if value not in _warned_truncations:  # mpris mode resends the same title
            _warned_truncations.add(value)
            console.warn(f"{name} truncated to {len(data)} characters")
    return data  # struct pads with \0


def format_rtts(rtts):
    ms = sorted(r * 1000 for r in rtts)
    if len(ms) == 1:
        return f"{ms[0]:.1f} ms"
    return f"min {ms[0]:.1f} / avg {sum(ms) / len(ms):.1f} / max {ms[-1]:.1f} ms"


def check_uint16(value, name):
    if not 0 <= value <= 0xFFFF:
        raise CliError(f"{name} must be between 0 and {format_time(0xFFFF)}")
    return value


def parse_time(value):
    """'42', '1:30' or '1:02:03' -> seconds"""
    try:
        seconds = 0
        for part in value.split(":"):
            seconds = seconds * 60 + int(part)
        return seconds
    except ValueError:
        raise CliError(f"invalid time {value!r} (expected seconds, m:ss or h:mm:ss)") from None


def format_time(seconds):
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"


def parse_status(value):
    if value in MEDIA_STATUS:
        return MEDIA_STATUS[value]
    try:
        return int(value)
    except ValueError:
        raise CliError(f"invalid status {value!r} (expected {'|'.join(MEDIA_STATUS)} or a number)") from None


def argparse_type(parse):
    """Turn a CliError-raising parser into an argparse type."""
    def wrapper(value):
        try:
            return parse(value)
        except CliError as error:
            raise argparse.ArgumentTypeError(str(error)) from None
    wrapper.__name__ = parse.__name__
    return wrapper


def find_port():
    ports = sorted(
        (p for p in list_ports.comports() if p.vid is not None),
        key=lambda p: p.device,
    )
    if not ports:
        raise CliError("no USB serial port found, is the board plugged in? (or use -p PORT)")
    if len(ports) == 1:
        return ports[0].device
    if not sys.stdin.isatty():
        names = ", ".join(p.device for p in ports)
        raise CliError(f"several serial ports found ({names}), pick one with -p PORT")
    print("Several serial ports found:")
    for index, port in enumerate(ports, 1):
        print(f"  {index}) {port.device}  {console.color(port.description, '2')}")
    while True:
        try:
            choice = input(f"Port [1-{len(ports)}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            raise SystemExit(1)
        if choice.isdigit() and 1 <= int(choice) <= len(ports):
            return ports[int(choice) - 1].device


# ---- MPRIS (Linux media players over D-Bus)

MPRIS_PREFIX = "org.mpris.MediaPlayer2."
MPRIS_PATH = "/org/mpris/MediaPlayer2"
MPRIS_PLAYER = "org.mpris.MediaPlayer2.Player"
MPRIS_STATUS = {"Playing": MEDIA_STATUS["playing"], "Paused": MEDIA_STATUS["stopped"],
                "Stopped": MEDIA_STATUS["stopped"]}
BOARD_VOLUME_MAX = 255  # api_uart_media_send_volume takes a uint8


class Mpris:
    def __init__(self, player_filter=None):
        try:
            from jeepney.io.blocking import open_dbus_connection
        except ImportError:
            raise CliError("MPRIS needs jeepney: uv add jeepney (or pip install jeepney)") from None
        try:
            self.connection = open_dbus_connection(bus="SESSION")
        except (OSError, KeyError) as error:
            raise CliError(f"cannot connect to the D-Bus session bus: {error}") from None
        self.player_filter = player_filter
        self.current = None
        self._playing = set()  # players seen playing at the previous snapshot
        self._volume_warned = set()

    def close(self):
        self.connection.close()

    def _call(self, message):
        from jeepney.wrappers import unwrap_msg
        start = time.monotonic()
        reply = unwrap_msg(self.connection.send_and_get_reply(message, timeout=1))
        elapsed = time.monotonic() - start
        if elapsed > 0.2:
            fields = message.header.fields
            console.verbose(f"slow D-Bus call {fields.get(3)} to {fields.get(6)}: {elapsed * 1000:.0f} ms")
        return reply

    def players(self):
        from jeepney.bus_messages import message_bus
        names = self._call(message_bus.ListNames())[0]
        players = sorted(
            n for n in names
            # playerctld only proxies the other players
            if n.startswith(MPRIS_PREFIX) and n != MPRIS_PREFIX + "playerctld"
        )
        if self.player_filter:
            players = [n for n in players if self.player_filter.lower() in n.lower()]
        return players

    def properties(self, player):
        from jeepney import DBusAddress, Properties
        address = DBusAddress(MPRIS_PATH, bus_name=player, interface=MPRIS_PLAYER)
        raw = self._call(Properties(address).get_all())[0]
        # jeepney returns variants as (signature, value)
        props = {key: value for key, (_, value) in raw.items()}
        props["Metadata"] = {key: value for key, (_, value) in props.get("Metadata", {}).items()}
        return props

    def snapshot(self):
        """State of the most relevant player: (player, props) or (None, None)."""
        states = {}
        for player in self.players():
            try:
                states[player] = self.properties(player)
            except Exception as error:  # player vanished or misbehaves
                console.verbose(f"cannot read {player}: {error}")
                continue
        playing = [p for p, props in states.items() if props.get("PlaybackStatus") == "Playing"]
        started = [p for p in playing if p not in self._playing]
        self._playing = set(playing)
        # Follow the last player that started playing, like playerctld: pausing
        # the current player must not hand the buttons to another one playing
        # in the background, so the next press resumes the same player
        if started and self.current not in started:
            chosen = started[0]
        elif self.current in states:
            chosen = self.current
        elif playing:
            chosen = playing[0]
        else:
            chosen = next(iter(states), None)
        if chosen != self.current:
            console.debug(f"following {chosen}")
        self.current = chosen
        return chosen, states.get(chosen)

    def call(self, player, method):
        from jeepney import DBusAddress, new_method_call
        address = DBusAddress(MPRIS_PATH, bus_name=player, interface=MPRIS_PLAYER)
        self._call(new_method_call(address, method))

    def set_volume(self, player, volume):
        from jeepney import DBusAddress, Properties
        address = DBusAddress(MPRIS_PATH, bus_name=player, interface=MPRIS_PLAYER)
        self._call(Properties(address).set("Volume", "d", volume))


def player_name(bus_name):
    # org.mpris.MediaPlayer2.firefox.instance_1_42 -> firefox
    return bus_name[len(MPRIS_PREFIX):].split(".")[0]


def media_from_props(props):
    metadata = props["Metadata"]
    artist = metadata.get("xesam:artist", [])
    if isinstance(artist, list):
        artist = ", ".join(artist)
    return {
        "title": str(metadata.get("xesam:title", "")),
        "artist": str(artist),
        "status": MPRIS_STATUS.get(props.get("PlaybackStatus"), MEDIA_STATUS["stopped"]),
        "position": clamp_seconds(props.get("Position", 0)),
        "duration": clamp_seconds(metadata.get("mpris:length", 0)),
    }


def extra_from_props(props):
    """What the UI shows and the board has no room for: the album and the cover
    (mpris:artUrl, a local path or an http(s) URL; "" when the player has none)."""
    metadata = props["Metadata"] if props else {}
    art = str(metadata.get("mpris:artUrl", ""))
    if art.startswith("file://"):
        art = urllib.parse.unquote(urllib.parse.urlparse(art).path)
    elif not art.startswith(("http://", "https://", "/")):
        art = ""
    return {"album": str(metadata.get("xesam:album", "")), "art": art}


def clamp_seconds(microseconds):
    try:
        return max(0, min(int(microseconds) // 1_000_000, 0xFFFF))
    except (TypeError, ValueError):
        return 0


def list_players(player_filter):
    mpris = Mpris(player_filter)
    try:
        players = mpris.players()
        if not players:
            print("no MPRIS player running")
        for player in players:
            try:
                media = media_from_props(mpris.properties(player))
            except Exception as error:
                print(f"{player_name(player):<12} {console.color(f'({error})', '2')}")
                continue
            status = next(k for k, v in MEDIA_STATUS.items() if v == media["status"])
            print(f"{player_name(player):<12} {status:<8} {media['title']!r} by {media['artist']!r}"
                  f" {console.color(player, '2')}")
    finally:
        mpris.close()


def relay_frame(mpris, player, name, payload):
    """Apply a PAUSE / NEXT / PREVIOUS / VOLUME frame from the board to an MPRIS player."""
    console.debug(f"handling {name} frame from the board")
    if player is None:
        console.warn(f"{name} pressed but no media player is running")
    elif name in MPRIS_ACTIONS:
        method, label = MPRIS_ACTIONS[name]
        console.sent(f"{player_name(player)}: {label}")
        try:
            mpris.call(player, method)
        except Exception as error:
            console.error(f"{label} failed: {error}")
    elif name == "VOLUME":
        volume = payload[0] / BOARD_VOLUME_MAX
        console.sent(f"{player_name(player)}: volume {volume:.0%}")
        try:
            mpris.set_volume(player, volume)
        except Exception as error:
            if player not in mpris._volume_warned:
                mpris._volume_warned.add(player)
                console.warn(f"{player_name(player)} refused the volume change: {error}")


class VolumeThrottle:
    """Coalesce the board's VOLUME frames (a potentiometer can send one per
    main loop): apply at most one every `interval` seconds, always ending on
    the last value received, and skip changes within `tolerance` (a fraction
    of the full range) of the last value applied, to ignore potentiometer
    noise. 0 and the maximum are always applied so both ends stay reachable."""

    def __init__(self, interval, tolerance=0.01):
        self.interval = interval
        self.tolerance = tolerance
        self.pending = None
        self.last_value = None
        self.last_time = -interval

    def submit(self, value):
        if self.pending is not None:
            console.debug(f"volume {self.pending} replaced by {value} (throttled)")
        self.pending = value

    def timeout(self, default):
        """How long a consumer may block before calling pop() (None = forever)."""
        if self.pending is None:
            return default
        wait = max(0.0, self.last_time + self.interval - time.monotonic())
        return wait if default is None else min(default, wait)

    def pop(self):
        """The volume to apply now, or None."""
        now = time.monotonic()
        if self.pending is None or now - self.last_time < self.interval:
            return None
        value, self.pending = self.pending, None
        if self.last_value is not None and value != self.last_value and value in (0, BOARD_VOLUME_MAX):
            pass  # always reach the ends exactly
        elif self.last_value is not None and abs(value - self.last_value) <= self.tolerance * BOARD_VOLUME_MAX:
            console.debug(f"volume {value} within {self.tolerance:.0%} of {self.last_value}, not applied")
            return None
        self.last_value, self.last_time = value, now
        return value


class MediaKeys:
    """Relay the board's media buttons to the active MPRIS player
    from a background thread (used by the shell and monitor modes)."""

    def __init__(self, device, player_filter=None, volume_interval=0.1, volume_tolerance=0.01):
        self.throttle = VolumeThrottle(volume_interval, volume_tolerance)
        try:
            self.mpris = Mpris(player_filter)
        except CliError as error:
            console.warn(f"board buttons won't control media players: {error}")
            self.mpris = None
            return
        self.device = device
        self.frames = queue.Queue()
        device.on_frame = lambda name, payload: self.frames.put((name, payload))
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def close(self):
        if self.mpris is None:
            return
        self.device.on_frame = None
        self.frames.put(None)
        self._thread.join()
        self.mpris.close()

    def _run(self):
        while True:
            try:
                frame = self.frames.get(timeout=self.throttle.timeout(None))
            except queue.Empty:
                frame = ()
            if frame is None:
                return
            if frame and frame[0] == "VOLUME":
                self.throttle.submit(frame[1][0])
                frame = ()
            volume = self.throttle.pop()
            if not frame and volume is None:
                continue
            try:
                player, _ = self.mpris.snapshot()
            except Exception as error:
                console.error(f"cannot list media players: {error}")
                continue
            if frame:
                relay_frame(self.mpris, player, *frame)
            if volume is not None:
                relay_frame(self.mpris, player, "VOLUME", bytes([volume]))


def mpris_sync(device, player_filter, interval, drift, resync, volume_interval=0.1, volume_tolerance=0.01,
               position_every=1.0, one_at_a_time=False):
    """Mirror the active MPRIS player on the board and relay the board's
    media buttons to it. one_at_a_time: the one that starts pauses the other
    (the robot's SD card starts: the PC's player pauses; the PC's player
    starts: the SD card pauses). Off by default: a video on the PC and the
    robot's music may well play together."""
    mpris = Mpris(player_filter)
    throttle = VolumeThrottle(volume_interval, volume_tolerance)
    frames = queue.Queue()
    device.on_frame = lambda name, payload: frames.put((name, payload))

    sent = None          # last media dict sent
    sent_time = 0.0
    player = None
    props = None
    robot_seq, robot_playing = device.robot_seq, False
    pc_playing = None  # unknown until the first poll: nothing paused for what played before
    next_poll = 0.0
    console.info("syncing MPRIS"
                 + (f" players matching {player_filter!r}" if player_filter else "")
                 + ", Ctrl-C to quit, or type quit")
    try:
        while device.connected:
            # Commands from the UI (or a terminal): the same actions as the
            # robot's buttons, on the PC player being mirrored
            if select.select([sys.stdin], [], [], 0)[0]:
                words = sys.stdin.readline().split()
                if not words or words[0] == "quit":
                    break
                commands = {"playpause": "PAUSE", "next": "NEXT", "prev": "PREVIOUS"}
                if words[0] == "one-at-a-time" and len(words) == 2 and words[1] in ("on", "off"):
                    one_at_a_time = words[1] == "on"
                    console.info(f"one plays at a time (the robot's SD card or the PC): {words[1]}")
                elif words[0] == "sd" and len(words) == 2 and words[1] in ROBOT_CONTROLS:
                    try:
                        device.robot_control(words[1])
                    except CliError as error:
                        console.error(f"SD card {words[1]} failed: {error}")
                elif words[0] in commands:
                    relay_frame(mpris, player, commands[words[0]], b"")
                    next_poll = 0.0
                elif len(words) == 2 and words[0] == "vol" and words[1].isdigit() and int(words[1]) <= 255:
                    relay_frame(mpris, player, "VOLUME", bytes([int(words[1])]))
                elif json_events is None:
                    console.error("unknown command (playpause | next | prev | vol N | sd playpause|next|prev | one-at-a-time on|off | quit)")
                else:
                    json_events.error(f"unknown command: {' '.join(words)}",
                                      "playpause | next | prev | vol N | sd playpause|next|prev | one-at-a-time on|off | quit")

            # The robot's own music: optionally, the SD card starting pauses the PC
            robot = device.robot_stale_check()
            if device.robot_seq != robot_seq:
                robot_seq = device.robot_seq
                now_playing = bool(robot) and robot["status"] == "playing"
                if (now_playing and not robot_playing and one_at_a_time and player and props
                        and props.get("PlaybackStatus") == "Playing"):
                    console.info(f"the robot plays its SD card: pausing {player_name(player)}")
                    try:
                        mpris.call(player, "Pause")  # not a toggle: never starts anything
                    except Exception as error:
                        console.error(f"pause failed: {error}")
                    next_poll = 0.0
                robot_playing = now_playing
            elif robot and robot["status"] != "playing":
                robot_playing = False

            # Handle board buttons
            until_poll = max(0.0, next_poll - time.monotonic())
            try:
                name, payload = frames.get(timeout=throttle.timeout(min(until_poll, 0.2)))
            except queue.Empty:
                pass
            else:
                if name == "VOLUME":
                    throttle.submit(payload[0])
                else:
                    relay_frame(mpris, player, name, payload)
                    if name in MPRIS_ACTIONS:
                        # Let the player update its status / track, then poll right away
                        time.sleep(0.2)
                        next_poll = 0.0
            volume = throttle.pop()
            if volume is not None:
                relay_frame(mpris, player, "VOLUME", bytes([volume]))
            if time.monotonic() < next_poll:
                continue
            next_poll = time.monotonic() + interval

            # Mirror the player
            console.debug("polling MPRIS players")
            previous_player = player
            player, props = mpris.snapshot()
            # Optionally, the PC's player starting pauses the robot's SD card
            now_pc = bool(props) and props.get("PlaybackStatus") == "Playing"
            if now_pc and pc_playing is False and one_at_a_time and device.robot_playing():
                console.info(f"{player_name(player)} plays: pausing the robot's SD card")
                try:
                    device.robot_control("playpause")  # the board pauses: it knows the SD card plays
                except CliError as error:
                    console.error(f"SD card pause failed: {error}")
            pc_playing = now_pc
            if player != previous_player:
                console.info(f"now following {player_name(player)}" if player else "no MPRIS player")
            media = media_from_props(props) if props else {
                "title": "", "artist": "", "status": MEDIA_STATUS["none"], "position": 0, "duration": 0,
            }

            now = time.monotonic()
            if sent is not None:
                expected = sent["position"]
                if sent["status"] == MEDIA_STATUS["playing"]:
                    expected += now - sent_time
                same_track = all(media[k] == sent[k] for k in ("title", "artist", "status", "duration"))
                # Live streams have no duration and a meaningless position: only
                # track / status changes matter. Some players don't expose
                # Position either: never treat that as a seek
                has_position = bool(props) and "Position" in props and media["duration"] > 0
                seeked = has_position and abs(media["position"] - expected) > drift
                stale = resync and now - sent_time >= resync
                # Polls are ~`interval` apart with some jitter: allow 10% early
                tick = (position_every and has_position and media["status"] == MEDIA_STATUS["playing"]
                        and now - sent_time >= position_every - interval * 0.1)
                if same_track and not seeked and not stale and not tick:
                    console.debug(f"{player_name(player) if player else 'no player'}: no change "
                                  f"(position {media['position']}s, expected {expected:.0f}s), not sending")
                    continue
                reason = ", ".join(
                    reason for reason, hit in (("track/status changed", not same_track), ("position drifted", seeked),
                                               ("resync", stale), ("position tick", tick)) if hit)
                # Only the position moved as expected: no line every second unless -v
                quiet = same_track and not seeked and not stale
            else:
                quiet, reason = False, None
            try:
                device.media_update(**media, quiet=quiet, reason=reason)
                if json_events is not None:
                    # The UI's mirror of what the robot's screen now shows
                    status = props.get("PlaybackStatus", "Stopped").lower() if props else "none"
                    json_events.state(
                        "music", f"{status} {media['artist']} - {media['title']} "
                                 f"{media['position']}/{media['duration']} s",
                        status=status, title=media["title"], artist=media["artist"],
                        position=media["position"], duration=media["duration"],
                        player=player_name(player) if player else "",
                        **extra_from_props(props),
                        volume=round(props["Volume"] * BOARD_VOLUME_MAX)
                        if props and "Volume" in props else None)
            except CliError as error:
                if not device.connected:
                    raise
                # A byte or an ACK got lost: keep syncing. Wait for the board to
                # drop the incomplete message (PAYLOAD_TIMEOUT) and resend it all
                console.error(f"{error}, resending in {RESEND_DELAY:g}s")
                sent = None
                next_poll = time.monotonic() + RESEND_DELAY
                continue
            sent, sent_time = media, now
    except CliError as error:
        console.error(error)
    finally:
        device.on_frame = None
        mpris.close()


# ---- Radar (LD2450 mmWave, from the text printed by mmwave_print_status())


# The board prints each LD2450 frame as:
#   [LD2450]
#     Cible 1 : x=-320mm  y=1450mm  v=0cm/s  res=360mm
#     Cible 2 : aucune cible
#     Cible 3 : aucune cible
LD2450_HEADER = "[LD2450]"
LD2450_TARGET = re.compile(
    r"Cible\s+([1-3])\s*:\s*(?:aucune cible|x=(-?\d+)mm\s+y=(-?\d+)mm\s+v=(-?\d+)cm/s\s+res=(\d+)mm)")
ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# The LD2450 sees +-60 degrees around its axis, up to 6 m
LD2450_FOV = math.radians(60)
RADAR_RING = 1000  # mm between distance rings
TARGET_COLORS = ("91", "92", "96")
RADAR_PANEL_WIDTH = 30

Target = collections.namedtuple("Target", "x y speed resolution")


class Ld2450Parser:
    """Rebuilds LD2450 frames from the board's text lines. Also reads lines
    saved from `monitor` (arrow prefix, colors), so any log can be replayed."""

    def __init__(self, on_frame):
        self.on_frame = on_frame
        self._targets = None

    def feed(self, line):
        """Returns True when the line belongs to a radar frame."""
        text = ANSI_ESCAPE.sub("", line).strip().removeprefix("←").strip()
        if text == LD2450_HEADER:
            self._targets = {}
            return True
        match = LD2450_TARGET.search(text)
        if match is None:
            return False
        if self._targets is None:  # header lost, keep the targets anyway
            self._targets = {}
        index = int(match[1])
        if match[2] is None:
            self._targets[index] = None
        else:
            self._targets[index] = Target(*(int(value) for value in match.group(2, 3, 4, 5)))
        if index == 3:
            self.on_frame([self._targets.get(i) for i in (1, 2, 3)])
            self._targets = None
        return True


class Radar:
    """Top-down view of the LD2450 targets: sensor at the bottom, looking up."""

    def __init__(self, max_range, trail, mirror):
        self.max_range = max_range  # mm
        self.trail = trail  # seconds
        self.mirror = mirror
        self.targets = [None, None, None]
        self.trails = [collections.deque() for _ in range(3)]
        self.frames = 0
        self.frame_times = collections.deque(maxlen=20)
        self.log = collections.deque(maxlen=100)
        self.started = time.monotonic()
        self.changed = threading.Event()
        self._lock = threading.Lock()
        self._background = None  # (width, height, cells), redrawn on resize only

    def on_frame(self, targets):
        now = time.monotonic()
        if self.mirror:
            targets = [t and t._replace(x=-t.x) for t in targets]
        with self._lock:
            self.frames += 1
            self.frame_times.append(now)
            self.targets = targets
            if self.trail > 0:
                for trail, target in zip(self.trails, targets):
                    if target is not None:
                        trail.append((now, target.x, target.y))
        self.changed.set()

    def add_log(self, text):
        with self._lock:
            self.log.append(ANSI_ESCAPE.sub("", text).rstrip())
        self.changed.set()

    def fps(self):
        if len(self.frame_times) < 2:
            return 0.0
        span = self.frame_times[-1] - self.frame_times[0]
        return (len(self.frame_times) - 1) / span if span > 0 else 0.0

    def render(self, cols, rows, title):
        now = time.monotonic()
        with self._lock:
            for trail in self.trails:
                while trail and now - trail[0][0] > self.trail:
                    trail.popleft()
            targets = list(self.targets)
            trails = [list(trail) for trail in self.trails]
            log = list(self.log)
        log_rows = max(2, min(6, rows // 5))
        plot_rows = max(3, rows - 2 - log_rows)  # - title - separator
        plot_cols = max(10, cols - RADAR_PANEL_WIDTH - 2)
        plot = self._plot(plot_cols, plot_rows, targets, trails)
        panel = self._panel(targets, now)

        lines = [style(fit(title, cols), "1")]
        for row in range(plot_rows):
            text, code = panel[row] if row < len(panel) else ("", None)
            lines.append(plot[row] + "  " + style(fit(text, RADAR_PANEL_WIDTH), code))
        lines.append(style("─" * cols, "2"))
        log = ([""] * log_rows + log)[-log_rows:]
        lines.extend(style(fit(text, cols), "2") for text in log)
        # No newline after the last row: the terminal would scroll
        return "\033[H" + "\n".join(line + "\033[K" for line in lines[:rows]) + "\033[J"

    def _scale(self, width, height):
        half_width = self.max_range * math.sin(LD2450_FOV)
        # A terminal cell is about twice as tall as wide: 1 row = 2 columns in mm
        col_mm = max(2 * half_width / (width - 1), self.max_range / (2 * (height - 1)))
        return col_mm, 2 * col_mm, (width - 1) // 2, height - 1

    def _plot(self, width, height, targets, trails):
        col_mm, row_mm, center, bottom = self._scale(width, height)
        cells = [list(row) for row in self._background_cells(width, height)]

        def put(x, y, char, code):
            col, row = round(center + x / col_mm), round(bottom - y / row_mm)
            if 0 <= col < width and 0 <= row < height:
                cells[row][col] = (char, code)

        for index, trail in enumerate(trails):
            for _, x, y in trail[:-1]:
                put(x, y, "•", "2;" + TARGET_COLORS[index])
        for index, target in enumerate(targets):
            if target is not None:
                put(target.x, target.y, str(index + 1), "1;7;" + TARGET_COLORS[index])
        return [render_cells(row) for row in cells]

    def _background_cells(self, width, height):
        if self._background and self._background[:2] == (width, height):
            return self._background[2]
        col_mm, row_mm, center, bottom = self._scale(width, height)

        def to_mm(col, row):
            return (col - center) * col_mm, (bottom - row) * row_mm

        def inside(x, y):
            return y >= 0 and math.hypot(x, y) <= self.max_range and abs(math.atan2(x, y)) <= LD2450_FOV

        cells = [[(" ", None)] * width for _ in range(height)]
        for row in range(height):
            for col in range(width):
                x, y = to_mm(col, row)
                if not inside(x, y):
                    continue
                neighbours = ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1))
                if not all(inside(*to_mm(*cell)) for cell in neighbours):
                    cells[row][col] = ("·", "37")  # field of view edge
                    continue
                # A ring crosses the cell when its corners sit on both sides of it
                corners = [math.hypot(x + dx * col_mm / 2, y + dy * row_mm / 2)
                           for dx in (-1, 1) for dy in (-1, 1)]
                if max(corners) // RADAR_RING > min(corners) // RADAR_RING:
                    cells[row][col] = ("·", "2")
        for distance in range(RADAR_RING, int(self.max_range) + 1, RADAR_RING):
            row = round(bottom - distance / row_mm)
            for offset, char in enumerate(f"{distance / 1000:g}m"):
                if 0 <= row < height and center + 1 + offset < width:
                    cells[row][center + 1 + offset] = (char, "2")
        cells[bottom][center] = ("▲", "1")
        self._background = (width, height, cells)
        return cells

    def _panel(self, targets, now):
        if self.frames:
            age = now - self.frame_times[-1]
            lines = [(f"LD2450  {self.fps():4.1f} fps  #{self.frames}", "1"),
                     (f"last frame {age:.1f} s ago", "31" if age > 1 else "2")]
        else:
            lines = [("LD2450  waiting for frames...", "1")]
            if now - self.started > 3:
                lines += [("no [LD2450] line yet:", "33"), ("is mmwave_update() running?", "33")]
        lines.append(("", None))
        for index, target in enumerate(targets):
            color = TARGET_COLORS[index]
            if target is None:
                lines += [(f"{index + 1}  no target", "2"), ("", None), ("", None)]
                continue
            distance = math.hypot(target.x, target.y)
            angle = math.degrees(math.atan2(target.x, target.y))
            lines += [(f"{index + 1}  {distance / 1000:.2f} m  {angle:+.0f}°", "1;" + color),
                      (f"   x {target.x / 1000:+.2f} m  y {target.y / 1000:+.2f} m", color),
                      (f"   {target.speed:+d} cm/s  res {target.resolution} mm", color)]
        return lines


def fit(text, width):
    return text[:width].ljust(width)


def style(text, code):
    return console.color(text, code) if code else text


def render_cells(cells):
    """[(char, color code)] -> one string, one escape sequence per color run."""
    parts = []
    for code, run in itertools.groupby(cells, key=lambda cell: cell[1]):
        parts.append(style("".join(char for char, _ in run), code))
    return "".join(parts)


def radar_view(radar, title, alive):
    """Full screen view until Ctrl-C or `alive()` turns false. Everything the
    script would print goes to the log pane at the bottom."""
    if not sys.stdout.isatty():
        raise CliError("radar draws in the terminal: run it from an interactive terminal")
    sys.stdout.write("\033[?1049h\033[?25l")  # alternate screen, hide the cursor
    console.sink = radar.add_log
    try:
        while alive():
            cols, rows = shutil.get_terminal_size()
            sys.stdout.write(radar.render(cols, rows, title))
            sys.stdout.flush()
            # Redraw on new data, and at least every 0.2 s for ages and trails
            radar.changed.wait(0.2)
            radar.changed.clear()
            time.sleep(0.03)  # at most ~30 redraws per second
    finally:
        console.sink = None
        sys.stdout.write("\033[?25h\033[?1049l")
        sys.stdout.flush()
        for line in list(radar.log)[-5:]:
            print(line)


def replay_log(path, radar, fps):
    """Feed a saved log (--record, or `monitor` output) to the radar, `fps`
    frames per second (the log has no timestamps)."""
    try:
        stream = sys.stdin if path == "-" else open(path, errors="replace")
    except OSError as error:
        raise CliError(f"cannot read {path}: {error.strerror}") from None
    parser = Ld2450Parser(radar.on_frame)

    def run():
        with stream:
            for line in stream:
                frames = radar.frames
                if not parser.feed(line):
                    if line.strip():
                        radar.add_log(line)
                elif radar.frames != frames and fps > 0:
                    time.sleep(1 / fps)
        radar.add_log(f"end of {path} ({radar.frames} frames), Ctrl-C to quit")

    threading.Thread(target=run, daemon=True).start()


def radar_live(device, radar, record):
    """Draw the frames the board prints, `record` saves every line it sends."""
    parser = Ld2450Parser(radar.on_frame)
    try:
        log_file = open(record, "w", buffering=1) if record else None
    except OSError as error:
        raise CliError(f"cannot write {record}: {error.strerror}") from None

    def on_line(text):
        if log_file is not None:
            log_file.write(text + "\n")
        return parser.feed(text)

    device.on_line = on_line
    try:
        radar_view(radar, f"LD2450 radar - {device.port} - Ctrl-C to quit", lambda: device.connected)
    finally:
        device.on_line = None
        if log_file is not None:
            log_file.close()
            console.info(f"saved the board's lines to {record}")


# ---- Interactive shell

SHELL_HELP = """\
commands:
  ping                          ping the board (shows round trip time)
  media <title> [artist] [status] [position] [duration]
                                send a media update, quote names with spaces
                                status: none|playing|stopped (default playing)
                                times: seconds, m:ss or h:mm:ss
                                e.g. media "Bohemian Rhapsody" Queen playing 0:42 5:54
  echo <text>                   echo mode (the board stays in it until reset)
  reset                         reboot the board
  (the board's play/pause, next, previous and volume buttons control the media player)
  clear                         clear the screen
  help                          show this help
  quit                          exit (or Ctrl-D)"""

SHELL_COMMANDS = ["ping", "media", "echo", "reset", "clear", "help", "quit"]


def setup_readline():
    if readline is None:
        return
    try:
        readline.read_history_file(HISTORY_FILE)
    except OSError:
        pass
    readline.set_history_length(500)

    def complete(text, state):
        buffer = readline.get_line_buffer()
        words = buffer.split()
        if len(words) <= 1 and not buffer.endswith(" "):
            options = SHELL_COMMANDS
        elif words[0] == "media" and len(shlex_split_partial(buffer)) in (3, 4):
            options = list(MEDIA_STATUS)  # third argument
        else:
            options = []
        matches = [o for o in options if o.startswith(text)]
        return matches[state] if state < len(matches) else None

    readline.set_completer(complete)
    readline.set_completer_delims(" ")
    if "libedit" in (readline.__doc__ or ""):
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")


def shlex_split_partial(line):
    try:
        words = shlex.split(line)
    except ValueError:
        words = line.split()
    if line.endswith(" "):
        words.append("")
    return words


def save_history():
    if readline is not None:
        try:
            readline.write_history_file(HISTORY_FILE)
        except OSError:
            pass


def shell(device, boot_timeout):
    print(f"Type {console.color('help', '1')} for commands, Tab to complete, Ctrl-D to quit.")
    setup_readline()
    # \001 / \002 tell readline the color codes take no space
    prompt = "\001\033[1;32m\002bernard>\001\033[0m\002 " if console.colors else "bernard> "
    try:
        while True:
            console.prompt = prompt.replace("\001", "").replace("\002", "")
            try:
                line = input(prompt).strip()
            except KeyboardInterrupt:
                print()
                continue
            except EOFError:
                print()
                return
            finally:
                console.prompt = None
            if not line:
                continue
            try:
                words = shlex.split(line)
            except ValueError as error:
                console.error(error)
                continue
            command, args = words[0], words[1:]
            try:
                if command == "ping":
                    device.ping()
                elif command == "echo":
                    if not args:
                        raise CliError("usage: echo <text>")
                    device.echo(" ".join(args))
                elif command == "media":
                    if not 1 <= len(args) <= 5:
                        raise CliError("usage: media <title> [artist] [status] [position] [duration]")
                    title, artist, status, position, duration = args + ["", "playing", "0", "0"][len(args) - 1:]
                    device.media_update(
                        title, artist, parse_status(status), parse_time(position), parse_time(duration)
                    )
                elif command == "reset":
                    device.reset(boot_timeout)
                elif command == "clear":
                    print("\033[H\033[2J", end="", flush=True)
                elif command == "help":
                    print(SHELL_HELP)
                elif command in ("quit", "exit"):
                    return
                else:
                    raise CliError(f"unknown command {command!r}, type help")
            except CliError as error:
                console.error(error)
            # Let the answer print before the next prompt
            device.wait_idle(max_wait=1.0, idle=0.15)
    finally:
        save_history()


# ---- Entry point


def _main(argv=None):
    """`bernard main [...]`: argv without the program and command names."""
    # -v / -d work before or after the command: bernard main -v mpris / bernard main mpris -v
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-v", "--verbose", action="count", default=argparse.SUPPRESS,
                        help="one line per event: why updates are sent, response times, lag spikes (-vv = -d)")
    common.add_argument("-d", "--debug", action="store_true", default=argparse.SUPPRESS,
                        help="everything, including raw bytes sent/received and each wait / poll")
    parser = argparse.ArgumentParser(prog="bernard main", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     parents=[common])
    parser.add_argument("-p", "--port", help="serial port (default: auto-detect)")
    parser.add_argument("--json", action="store_true",
                        help="one JSON event per line on stdout, for the UI (see bernard/events.py); "
                             "today only monitor reports its lines as events")
    parser.add_argument("-b", "--baudrate", type=int, default=250000,
                        help="must match BAUD in firmware lib/includes/uart.h (default: 250000)")
    parser.add_argument("--window", type=int, default=2,
                        help="max bytes sent without ACK from the board (default: 2, the ATmega UART buffer; "
                             "1 is ~2x slower but survives a corrupted byte read as a false ACK)")
    parser.add_argument("--ack-timeout", type=float, default=0.5,
                        help="max seconds to wait for the ACK of a byte (default: 0.5)")
    # Only used with firmware that doesn't ACK: it reads the UART by polling
    # from its main loop, bytes arriving during a slow iteration are lost
    # (measured: 2 ms -> 54/133 bytes, 12 ms -> 132/133, 20 ms -> all)
    parser.add_argument("--byte-delay", type=float, default=0.02,
                        help="seconds between sent bytes when the board doesn't ACK (default: 0.02)")
    parser.add_argument("--boot-timeout", type=float, default=3.0,
                        help="max seconds to wait for the board to boot (default: 3)")
    parser.add_argument("--volume-interval", type=float, default=0.1,
                        help="apply at most one volume change from the board every N seconds (default: 0.1)")
    parser.add_argument("--volume-tolerance", type=float, default=1.0,
                        help="ignore board volume changes of at most this many percent (default: 1)")
    parser.add_argument("--wait", type=float, default=2.0,
                        help="max seconds to wait for the answer of a one-shot command (default: 2)")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    shell_parser = sub.add_parser("shell", parents=[common], help="interactive mode (default)")
    shell_parser.add_argument("--player", help="board buttons only control players whose name contains this")
    sub.add_parser("ping", parents=[common], help="ping the board")
    media = sub.add_parser("media", parents=[common], help="send a media update")
    media.add_argument("title", nargs="?", default="")
    media.add_argument("artist", nargs="?", default="")
    media.add_argument("-s", "--status", type=argparse_type(parse_status), default=MEDIA_STATUS["playing"],
                       help="none|playing|stopped or a number (default: playing)")
    media.add_argument("--position", type=argparse_type(parse_time), default=0,
                       help="seconds, m:ss or h:mm:ss")
    media.add_argument("--duration", type=argparse_type(parse_time), default=0,
                       help="seconds, m:ss or h:mm:ss")
    echo = sub.add_parser("echo", parents=[common], help="enter echo mode (stays in it until device reset)")
    echo.add_argument("text")
    monitor = sub.add_parser("monitor", parents=[common],
                             help="print what the board sends, its media buttons control the media player")
    monitor.add_argument("--player", help="board buttons only control players whose name contains this")
    mpris = sub.add_parser("mpris", parents=[common], help="mirror the playing media player (Spotify, Firefox, mpv...) on the board")
    mpris.add_argument("--player", help="only follow players whose name contains this (e.g. spotify)")
    mpris.add_argument("--interval", type=float, default=1.0,
                       help="seconds between player polls (default: 1)")
    mpris.add_argument("--drift", type=float, default=2.0,
                       help="resend when the position drifts more than this, e.g. after a seek (default: 2)")
    mpris.add_argument("--position-every", type=float, default=1.0,
                       help="while playing, resend every N seconds so the board's position advances "
                            "(0 = off, default: 1; checked at each --interval poll)")
    mpris.add_argument("--one-at-a-time", action="store_true",
                       help="the one that starts pauses the other: the robot's SD card or the PC's player "
                            "(stdin: one-at-a-time on|off)")
    mpris.add_argument("--resync", type=float, default=0,
                       help="also resend every N seconds while nothing changes (default: off)")
    players = sub.add_parser("players", parents=[common], help="list running MPRIS players (no board needed)")
    players.add_argument("--player", help="name filter")
    radar = sub.add_parser("radar", parents=[common],
                           help="live top-down view of the LD2450 mmWave targets the board prints")
    radar.add_argument("--replay", metavar="FILE",
                       help="draw a saved log instead (--record or monitor output, '-' = stdin), no board needed")
    radar.add_argument("--fps", type=float, default=10.0,
                       help="replay speed in frames per second (default: 10, the LD2450 rate)")
    radar.add_argument("--record", metavar="FILE", help="also save every line the board sends to FILE")
    radar.add_argument("--range", type=float, default=6.0, help="meters shown (default: 6, the LD2450 max)")
    radar.add_argument("--trail", type=float, default=2.0,
                       help="seconds of trail behind the targets (default: 2, 0 = off)")
    radar.add_argument("--mirror", action="store_true", help="swap left and right")

    args = parser.parse_args(argv)
    console.verbosity = 2 if getattr(args, "debug", False) else min(getattr(args, "verbose", 0), 2)
    global json_events
    if args.json:
        json_events = Emitter(json_mode=True)
        console.out = sys.stderr
    if args.command == "players":
        try:
            list_players(args.player)
        except CliError as error:
            console.error(error)
            return 1
        return 0
    if args.command == "radar":
        radar = Radar(args.range * 1000, args.trail, args.mirror)
        if args.replay:
            try:
                replay_log(args.replay, radar, args.fps)
                radar_view(radar, f"LD2450 radar - replay {args.replay} - Ctrl-C to quit", lambda: True)
            except CliError as error:
                console.error(error)
                return 1
            except KeyboardInterrupt:
                pass
            return 0

    device = None
    try:
        if args.window < 1:
            raise CliError("--window must be at least 1")
        device = Device(args.port or find_port(), args.baudrate, args.byte_delay, args.window, args.ack_timeout)
        device.wait_boot(args.boot_timeout)
        if args.command == "ping":
            device.ping()
        elif args.command == "echo":
            device.echo(args.text)
        elif args.command == "media":
            device.media_update(args.title, args.artist, args.status, args.position, args.duration)
        elif args.command == "monitor":
            if json_events is None:
                console.info("listening, Ctrl-C to quit, or type quit")
            keys = MediaKeys(device, args.player, args.volume_interval, args.volume_tolerance / 100)
            try:
                while device.connected:
                    device.robot_stale_check()
                    if select.select([sys.stdin], [], [], 0.2)[0]:
                        line = sys.stdin.readline()
                        if not line or line.strip() == "quit":
                            break
            finally:
                keys.close()
            return 0 if device.connected else 1
        elif args.command == "radar":
            radar_live(device, radar, args.record)
            return 0 if device.connected else 1
        elif args.command == "mpris":
            mpris_sync(device, args.player, args.interval, args.drift, args.resync,
                       args.volume_interval, args.volume_tolerance / 100, args.position_every,
                       args.one_at_a_time)
            return 0 if device.connected else 1
        else:
            keys = MediaKeys(device, getattr(args, "player", None), args.volume_interval,
                             args.volume_tolerance / 100)
            try:
                shell(device, args.boot_timeout)
            finally:
                keys.close()
            return 0
        device.wait_idle(args.wait)
    except (CliError, serial.SerialException) as error:
        if json_events is not None:
            json_events.error(str(error))
        else:
            console.error(error)
        return 1
    except KeyboardInterrupt:
        console.print("")
    finally:
        if device is not None:
            device.close()
    return 0


def main(argv=None):
    """Entry point: the done event of the JSON contract is always the last line."""
    code = _main(argv)
    if json_events is not None:
        json_events.done(code == 0)
    return code

#!/usr/bin/env python3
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
    media_api.py                                  interactive shell
    media_api.py ping
    media_api.py media "Bohemian Rhapsody" Queen --position 0:42 --duration 5:54
    media_api.py monitor
    media_api.py mpris                            mirror Spotify/Firefox/mpv... on the board
    media_api.py players                          list MPRIS players
    media_api.py -v mpris                         verbose: why updates are sent, response times
    media_api.py -d mpris                         debug: everything, including raw bytes

Requires pyserial: pip install pyserial
"""

import argparse
import collections
import errno
import os
import queue
import shlex
import struct
import sys
import threading
import time
import unicodedata
from pathlib import Path

import serial
from serial.tools import list_ports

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

# Client command type -> payload size (see client_command_type_t)
CLIENT_COMMANDS = {
    ord("p"): ("PAUSE", 0),
    ord("n"): ("NEXT", 0),
    ord("b"): ("PREVIOUS", 0),
    ord("v"): ("VOLUME", 1),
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
        self._start = time.monotonic()
        self._lock = threading.Lock()

    def color(self, text, code):
        return f"\033[{code}m{text}\033[0m" if self.colors else text

    def print(self, text):
        with self._lock:
            if self.prompt is not None and readline is not None:
                buffer = readline.get_line_buffer()
                sys.stdout.write(f"\r\033[K{text}\n{self.prompt}{buffer}")
            else:
                sys.stdout.write(text + "\n")
            sys.stdout.flush()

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


class CliError(Exception):
    pass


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
        self._rx = collections.deque()  # received bytes not parsed yet
        self._last_volume_frame = None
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
                    console.received(line.decode(errors="replace") + console.color(" (no newline)", "2"))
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
                console.error("board disconnected")

    def _on_line(self, text):
        if text == "PONG" and self._ping_time is not None:
            elapsed = (time.monotonic() - self._ping_time) * 1000
            self._ping_time = None
            text += console.color(f" ({elapsed:.0f} ms)", "2")
        console.received(text)
        if text.startswith("Started"):
            self._started.set()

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
               position_every=1.0):
    """Mirror the active MPRIS player on the board and relay the board's
    media buttons to it."""
    mpris = Mpris(player_filter)
    throttle = VolumeThrottle(volume_interval, volume_tolerance)
    frames = queue.Queue()
    device.on_frame = lambda name, payload: frames.put((name, payload))

    sent = None          # last media dict sent
    sent_time = 0.0
    player = None
    next_poll = 0.0
    console.info("syncing MPRIS"
                 + (f" players matching {player_filter!r}" if player_filter else "")
                 + ", Ctrl-C to quit")
    try:
        while device.connected:
            # Handle board buttons
            until_poll = max(0.0, next_poll - time.monotonic())
            try:
                name, payload = frames.get(timeout=throttle.timeout(until_poll))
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


def main():
    # -v / -d work before or after the command: media_api.py -v mpris / media_api.py mpris -v
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-v", "--verbose", action="count", default=argparse.SUPPRESS,
                        help="one line per event: why updates are sent, response times, lag spikes (-vv = -d)")
    common.add_argument("-d", "--debug", action="store_true", default=argparse.SUPPRESS,
                        help="everything, including raw bytes sent/received and each wait / poll")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     parents=[common])
    parser.add_argument("-p", "--port", help="serial port (default: auto-detect)")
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
    mpris.add_argument("--resync", type=float, default=0,
                       help="also resend every N seconds while nothing changes (default: off)")
    players = sub.add_parser("players", parents=[common], help="list running MPRIS players (no board needed)")
    players.add_argument("--player", help="name filter")

    args = parser.parse_args()
    console.verbosity = 2 if getattr(args, "debug", False) else min(getattr(args, "verbose", 0), 2)
    if args.command == "players":
        try:
            list_players(args.player)
        except CliError as error:
            console.error(error)
            return 1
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
            console.info("listening, Ctrl-C to quit")
            keys = MediaKeys(device, args.player, args.volume_interval, args.volume_tolerance / 100)
            try:
                while device.connected:
                    time.sleep(0.2)
            finally:
                keys.close()
            return 1
        elif args.command == "mpris":
            mpris_sync(device, args.player, args.interval, args.drift, args.resync,
                       args.volume_interval, args.volume_tolerance / 100, args.position_every)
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
    except CliError as error:
        console.error(error)
        return 1
    except KeyboardInterrupt:
        print()
    finally:
        if device is not None:
            device.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Talk to the main_pcb UART API (see firmware/main_pcb/srcs/services/api/api_uart.c).

Host -> device:
    'p'                       ping, device answers "PONG\\n\\r"
    'e' <bytes...> EOT        echo mode (device never leaves it until reset)
    'm' <payload>             media update, payload = api_media_update_t (exactly 133 bytes,
                              no terminator; the board gives up after 100 ms of silence)

Device -> host:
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
    media_api.py -d mpris                         debug: show raw bytes and what the script waits for

Requires pyserial: pip install pyserial
"""

import argparse
import collections
import os
import queue
import shlex
import struct
import sys
import threading
import time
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
        self.debug_enabled = False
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

    def debug(self, text):
        if self.debug_enabled:
            elapsed = time.monotonic() - self._start
            self.print(self.color(f"[{elapsed:8.3f}] {text}", "34"))

    def debug_bytes(self, label, data):
        if self.debug_enabled:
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


class Device:
    def __init__(self, port, baudrate, byte_delay):
        try:
            self.serial = serial.Serial(port, baudrate, timeout=0.1)
        except serial.SerialException as error:
            hint = ""
            if isinstance(error.__context__, PermissionError) or "Permission" in str(error):
                hint = " (add yourself to the dialout group: sudo usermod -aG dialout $USER)"
            elif "busy" in str(error).lower():
                hint = " (port already used by another program?)"
            raise CliError(f"cannot open {port}: {error.strerror or error}{hint}") from None
        console.debug(f"opened {port} at {baudrate} baud, {byte_delay * 1000:g} ms between sent bytes")
        self.port = port
        # The firmware polls the RX register from its main loop with no buffer,
        # so bytes sent back-to-back get dropped: pace them.
        self.byte_delay = byte_delay
        self.connected = True
        self.last_rx = time.monotonic()
        self._ping_time = None
        # Called from the reader thread with (name, payload) for each client frame
        self.on_frame = None
        self._rx = collections.deque()  # received bytes not parsed yet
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
            console.warn('no "Started !" from the board, sending anyway')
        else:
            console.debug(f"board booted after {(time.monotonic() - start) * 1000:.0f} ms")

    def reset(self, boot_timeout):
        self._started.clear()
        console.debug("toggling DTR to reset the board")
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

    def write(self, data):
        if not self.connected:
            raise CliError("board disconnected")
        console.debug_bytes("TX", data)
        start = time.monotonic()
        try:
            for byte in data:
                self.serial.write(bytes([byte]))
                self.serial.flush()
                if self.byte_delay:
                    time.sleep(self.byte_delay)
        except serial.SerialException as error:
            self.connected = False
            raise CliError(f"write failed: {error}") from None
        console.debug(f"TX done in {(time.monotonic() - start) * 1000:.0f} ms")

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

    def media_update(self, title, artist, status, position, duration):
        position = check_uint16(position, "position")
        duration = check_uint16(duration, "duration")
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
        console.sent(
            f"media {title!r} by {artist!r} [{status_name} "
            f"{format_time(position)}/{format_time(duration)}]"
        )
        self.write(b"m" + payload)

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
            console.frame(f"[VOLUME {payload[0]}]")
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
                self._rx.extend(chunk)
                continue
            now = time.monotonic()
            if timeout is not None and now - start >= timeout:
                if waiting_for:
                    console.debug(f"gave up waiting for {waiting_for} after {timeout:g}s")
                return None
            if waiting_for and now - last_report >= 1.0:
                console.debug(f"still waiting for {waiting_for} ({now - start:.1f}s)")
                last_report = now
        raise OSError("closed")


# ---- Value helpers


def encode_str(value, name):
    data = value.encode()
    if len(data) >= MEDIA_STRING_SIZE:
        data = data[: MEDIA_STRING_SIZE - 1]
        # Don't cut a UTF-8 character in half
        data = data.decode(errors="ignore").encode()
        console.warn(f"{name} truncated to {len(data)} bytes")
    return data  # struct pads with \0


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
            console.debug(f"slow D-Bus call {fields.get(3)} to {fields.get(6)}: {elapsed * 1000:.0f} ms")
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
                console.debug(f"cannot read {player}: {error}")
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


def mpris_sync(device, player_filter, interval, drift, resync, volume_interval=0.1, volume_tolerance=0.01):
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
                # Some players don't expose Position: never treat that as a seek
                seeked = bool(props) and "Position" in props and abs(media["position"] - expected) > drift
                stale = resync and now - sent_time >= resync
                if same_track and not seeked and not stale:
                    console.debug(f"{player_name(player) if player else 'no player'}: no change "
                                  f"(position {media['position']}s, expected {expected:.0f}s), not sending")
                    continue
                console.debug("sending because " + ", ".join(
                    reason for reason, hit in (("track/status changed", not same_track),
                                               ("position drifted", seeked), ("resync", stale)) if hit))
            device.media_update(**media)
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
    # -d works before or after the command: media_api.py -d ping / media_api.py ping -d
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-d", "--debug", action="store_true", default=argparse.SUPPRESS,
                        help="print raw bytes sent/received and what the script waits for")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     parents=[common])
    parser.add_argument("-p", "--port", help="serial port (default: auto-detect)")
    parser.add_argument("-b", "--baudrate", type=int, default=115200)
    # The firmware reads the UART by polling from its main loop, without an RX
    # buffer: bytes arriving during a slow loop iteration are lost (measured on
    # the board: 2 ms -> 54/133 bytes, 12 ms -> 132/133, 20 ms -> all)
    parser.add_argument("--byte-delay", type=float, default=0.02,
                        help="seconds between sent bytes (default: 0.02)")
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
    mpris.add_argument("--resync", type=float, default=0,
                       help="also resend every N seconds while nothing changes (default: off)")
    players = sub.add_parser("players", parents=[common], help="list running MPRIS players (no board needed)")
    players.add_argument("--player", help="name filter")

    args = parser.parse_args()
    console.debug_enabled = getattr(args, "debug", False)
    if args.command == "players":
        try:
            list_players(args.player)
        except CliError as error:
            console.error(error)
            return 1
        return 0

    device = None
    try:
        device = Device(args.port or find_port(), args.baudrate, args.byte_delay)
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
                       args.volume_interval, args.volume_tolerance / 100)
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

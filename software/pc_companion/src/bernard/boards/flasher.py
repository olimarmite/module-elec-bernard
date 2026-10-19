"""Flash the boards. Both are reached through the main board's USB:

  - main (ATmega2560, Arduino bootloader): avrdude straight on the port
  - bonus (ATmega1284P, Urboot, on the main's J10): the main runs the flasher
    firmware (firmware/tool/flasher) for the time of it, then gets its own
    firmware back

Firmware built with the boards' Makefiles (`make hex`), in this repository.
"""
import os
import select
import subprocess
import time
from pathlib import Path

from bernard.serial_port import open_port

FIRMWARE = Path(__file__).resolve().parents[4] / "firmware"
MAIN_HEX = FIRMWARE / "main_pcb/build/artifacts/main.hex"
BONUS_HEX = FIRMWARE / "bonus_pcb/build/artifacts/main.hex"
FLASHER_HEX = FIRMWARE / "tool/flasher/build/flasher.hex"

# Where make / avrdude write their output: the terminal, or stderr in JSON
# mode (stdout then carries only events)
TOOL_OUTPUT = None

BRIDGE_BAUDRATE = 250000  # main <-> PC and main <-> bonus; Urboot follows (autobaud)


class FlashError(Exception):
    pass


def build(board):
    """make hex for "main_pcb", "bonus_pcb" or "tool/flasher" (its default target)."""
    target = [] if board == "tool/flasher" else ["hex"]
    _run(["make", "-C", str(FIRMWARE / board), *target])


def flash_main(port, hex_path):
    """Any firmware for the main board: its own or the flasher."""
    _run(["avrdude", "-c", "wiring", "-p", "atmega2560", "-b", "115200", "-P", port,
          "-D", "-U", f"flash:w:{hex_path}:i"])


def flash_bonus(port, hex_path, trace=None):
    """The bonus board, the flasher firmware already on the main board."""
    serial_port = open_port(port, BRIDGE_BAUDRATE)
    try:
        if not _wait_for(serial_port, b"FLASHER READY", 6):  # opening the port resets the main
            raise FlashError("no 'FLASHER READY' from the main board: is the flasher on it?")
        # -b only matters on a real port: the pty passes bytes, the main's UARTs set the rate
        command = ["avrdude", "-c", "urclock", "-p", "m1284p", "-b", str(BRIDGE_BAUDRATE),
                   "-P", "PTY", "-x", "noautoreset", "-x", "nometadata", "-D",
                   "-U", f"flash:w:{hex_path}:i"]
        if _avrdude_through_bridge(serial_port, command, trace) != 0:
            raise FlashError("avrdude failed on the bonus board")
        _wait_for(serial_port, b"BONUS FLASH done", 3)
    finally:
        serial_port.close()


def update_bonus(port, hex_path=None, keep_flasher=False, log=print):
    """The whole sequence: bonus built, flasher on the main, bonus flashed,
    main firmware back (built) unless keep_flasher."""
    if hex_path is None:
        log("building the bonus firmware")
        build("bonus_pcb")
        hex_path = BONUS_HEX
    log("flasher firmware on the main board")
    build("tool/flasher")
    flash_main(port, FLASHER_HEX)
    log(f"flashing the bonus board with {hex_path}")
    flash_bonus(port, hex_path)
    if keep_flasher:
        log("the flasher stays on the main board")
        return
    log("main firmware back on the main board")
    build("main_pcb")
    flash_main(port, MAIN_HEX)


def _run(command):
    if subprocess.run(command, stdout=TOOL_OUTPUT).returncode != 0:
        raise FlashError(f"failed: {' '.join(command)}")


def _wait_for(serial_port, text, timeout):
    seen = b""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        seen += serial_port.read(256)
        if text in seen:
            return True
    return False


def _avrdude_through_bridge(serial_port, command, trace):
    """avrdude on a pty, bytes forwarded to/from the real port until it exits
    (on the real port, avrdude would toggle DTR and reset the main).

    The bridge is entered ('f': the main resets the bonus into Urboot, 1 s
    window) only on avrdude's first sync: the window is too short for
    avrdude's start-up. The syncs sent before the main answers are dropped
    (avrdude retries): each sync it sees must get one answer at most."""
    start = time.monotonic()
    master, slave = os.openpty()
    command = [os.ttyname(slave) if arg == "PTY" else arg for arg in command]
    process = subprocess.Popen(command, stdout=TOOL_OUTPUT)
    reply, bridged, asked = b"", False, None

    def show(way, data):
        if trace:
            trace(f"{(time.monotonic() - start) * 1000:7.1f} ms {way} {data.hex(' ')}")

    try:
        while process.poll() is None:
            ready = select.select([master, serial_port.fd], [], [], 0.05)[0]
            if master in ready:
                data = os.read(master, 4096)
                show("->", data)
                if bridged:
                    serial_port.write(data)
                elif asked is None:
                    serial_port.reset_input_buffer()
                    serial_port.write(b"f")
                    asked = time.monotonic()
            if serial_port.fd in ready:
                data = serial_port.read(serial_port.in_waiting or 1)
                if data and bridged:
                    show("<-", data)
                    os.write(master, data)
                elif data:
                    reply += data
            if not bridged and asked is not None:
                if b"BONUS FLASH" in reply:
                    bridged = True  # held bytes dropped: replies to them would pile up in avrdude
                elif time.monotonic() - asked > 2:
                    process.terminate()
                    raise FlashError("the main board did not enter the flash bridge")
        return process.wait()
    finally:
        os.close(master)
        os.close(slave)

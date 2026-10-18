#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyserial>=3.5"]
# ///
"""Flash the bonus board through the main board (USB on the main's CH340, bonus on J10).

  uv run tools/flash_via_main.py build/artifacts/main.hex
  uv run tools/flash_via_main.py main.hex --port /dev/ttyUSB1
  uv run tools/flash_via_main.py -- -x showversion     # only talk to the bootloader

1. opens the main's port: that resets the main (DTR), waits for its "Started !"
2. runs avrdude -c urclock on a pseudo terminal that this script forwards to the
   port, which stays open: avrdude toggles DTR when it opens a port (even with
   -x noautoreset), on the real port that would reset the main and end the bridge
3. on avrdude's first sync, sends 'f' (main_pcb api_uart.c): the main resets
   the bonus board into its bootloader (Urboot, autobaud, 1 s window) through
   PD4, answers "BONUS FLASH" and becomes a bridge USART0 <-> USART1
4. the main leaves the bridge after 1.5 s of silence
"""
import argparse
import array
import errno
import fcntl
import os
import select
import subprocess
import sys
import termios
import time

import serial

BAUD = 250000  # main <-> PC and main <-> bonus, exact at 16 MHz; Urboot follows (autobaud)


def open_port(path):
    """pyserial 3.5 fails on Linux for rates without a Bxxx constant (250000 has
    none): open at 9600, then set the exact rate with termios2 / BOTHER like
    pc_companion/media_api.py"""
    try:
        return serial.Serial(path, BAUD, timeout=0.05)
    except termios.error as e:
        if e.args[0] != errno.EINVAL:
            raise
    port = serial.Serial(path, 9600, timeout=0.05)
    bother, cbaud = 0o010000, 0o010017

    def exact_rate(attrs):
        attrs[2] = (attrs[2] & ~cbaud) | bother  # c_cflag
        attrs[9] = attrs[10] = BAUD              # c_ispeed, c_ospeed
    termios2(port, exact_rate)
    return port


def termios2(port, change):
    """struct termios2 ioctls (asm-generic): plain tcsetattr() refuses a BOTHER rate"""
    tcgets2, tcsets2 = 0x802C542A, 0x402C542B
    attrs = array.array("i", [0] * 64)
    fcntl.ioctl(port.fd, tcgets2, attrs)
    change(attrs)
    fcntl.ioctl(port.fd, tcsets2, attrs)


def wait_for(port, text, timeout):
    seen = b""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        seen += port.read(256)
        if text in seen:
            return True
    return False


def run_avrdude(port, cmd, trace=False):
    """avrdude on a pty, bytes forwarded to/from the real port until it exits.
    The bridge is entered ('f': the main resets the bonus board) only once
    avrdude has sent its first sync: the bootloader's 1 s window is too short
    for avrdude's start-up + sync. The syncs sent until the main answers are
    dropped (avrdude retries), each one it sees must get one answer at most."""
    t0 = time.monotonic()

    def log(way, data):
        if trace:
            print(f"{(time.monotonic() - t0) * 1000:7.1f} ms {way} {data.hex(' ')}", file=sys.stderr)
    master, slave = os.openpty()
    cmd = [c if c != "PTY" else os.ttyname(slave) for c in cmd]
    print(" ".join(cmd))
    proc = subprocess.Popen(cmd)
    reply, bridged, asked = b"", False, None
    while proc.poll() is None:
        ready = select.select([master, port.fd], [], [], 0.05)[0]
        if master in ready:
            data = os.read(master, 4096)
            log("->", data)
            if bridged:
                port.write(data)
            elif asked is None:
                port.reset_input_buffer()
                port.write(b"f")
                asked = time.monotonic()
        if port.fd in ready:
            data = port.read(port.in_waiting or 1)  # read(4096) waits for its timeout
            if data and bridged:
                log("<-", data)
                os.write(master, data)
            elif data:
                reply += data
        if not bridged and asked is not None:
            if b"BONUS FLASH" in reply:
                log("bridge", b"")
                bridged = True  # held bytes dropped: replies to them would pile up in avrdude's input
            elif time.monotonic() - asked > 2:
                print("the main board did not enter the bonus flash bridge (old main firmware?)")
                proc.terminate()
    proc.wait()
    os.close(master)
    os.close(slave)
    return proc.returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hex", nargs="?", help="firmware to write (none: only the extra avrdude args)")
    ap.add_argument("--port", default="/dev/ttyUSB0", help="the main board's CH340")
    ap.add_argument("--avrdude", default="avrdude")
    ap.add_argument("--trace", action="store_true", help="print the bytes avrdude exchanges")
    argv = sys.argv[1:]
    extra = argv[argv.index("--") + 1:] if "--" in argv else []  # more avrdude args, after --
    args = ap.parse_args(argv[:len(argv) - len(extra) - (1 if "--" in argv else 0)])

    try:
        port = open_port(args.port)
    except serial.SerialException as e:
        sys.exit(f"cannot open {args.port}: {e}")
    print(f"{args.port}: waiting for the main board to boot...")
    if not wait_for(port, b"Started !", 6):
        print("no 'Started !' from the main board, trying anyway")
    time.sleep(0.2)  # the main's screen / eyes init after the banner

    # -b only matters on a real port: the pty passes bytes, the main's UARTs set the rate
    cmd = [args.avrdude, "-c", "urclock", "-p", "m1284p", "-b", str(BAUD), "-P", "PTY", "-x", "noautoreset"]
    if args.hex:
        cmd += ["-x", "nometadata", "-D", "-U", f"flash:w:{args.hex}:i"]
    returncode = run_avrdude(port, cmd + extra, args.trace)

    if not wait_for(port, b"BONUS FLASH done", 3):
        print("the main board did not report the end of the bridge")
    port.close()
    sys.exit(returncode)


if __name__ == "__main__":
    main()

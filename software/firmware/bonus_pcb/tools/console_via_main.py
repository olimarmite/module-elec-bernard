#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyserial>=3.5"]
# ///
"""Bonus board console through the main board's flash bridge (debug).

The link build (SOURCE=main) has no console: flash a console build at the
bridge rate first, then read it here:

  make BUILD_DIR=build/console/ SOURCE=stream UART_BAUD=250000 hex
  uv run tools/flash_via_main.py build/console/artifacts/main.hex
  uv run tools/console_via_main.py [seconds]          # Ctrl-C to stop

'f' resets the bonus board (PD4) and opens the bridge; a 0x00 every 0.5 s
keeps it open (the main leaves it after 1.5 s without a byte from the PC),
the console ignores it. None during the bootloader's 1 s window: bytes keep
Urboot waiting. Reflash the SOURCE=main build when done (make flash-main).
"""
import sys
import time

import flash_via_main as bridge

KEEP_ALIVE = 0.5  # s, the main's BONUS_FLASH_IDLE_TIMEOUT is 1.5 s


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else float("inf")
    port = bridge.open_port("/dev/ttyUSB0")
    bridge.wait_for(port, b"Started !", 6)
    time.sleep(0.3)
    port.write(b"f")
    start = time.monotonic()
    last = start + 1.0  # first keep-alive after the bootloader window
    buf = b""
    try:
        while time.monotonic() - start < seconds:
            if time.monotonic() - last > KEEP_ALIVE:
                port.write(b"\x00")
                last = time.monotonic()
            buf += port.read(port.in_waiting or 1)
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.replace(b"\x06", b"").strip()
                if line:
                    print(f"{time.monotonic() - start:6.1f}s {line.decode(errors='replace')}", flush=True)
    except KeyboardInterrupt:
        pass
    port.close()


if __name__ == "__main__":
    main()

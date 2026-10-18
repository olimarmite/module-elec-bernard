#!/usr/bin/env bash
# Flash the bonus board through the main board (USB on the main, bonus on J10).
#
#   scripts/flash_bonus.sh                    build the bonus firmware and flash it
#   scripts/flash_bonus.sh --port /dev/ttyUSB1
#   scripts/flash_bonus.sh --hex other.hex    flash this file instead of building
#   scripts/flash_bonus.sh --keep-flasher     leave the flasher on the main board, to
#                                             flash again: make -C software/firmware/tool/flasher bonus
#
# 1. builds the bonus firmware (bonus_pcb, default build options)
# 2. puts the flasher firmware on the main board (software/firmware/tool/flasher)
# 3. flashes the bonus board through it
# 4. puts the main firmware back (main_pcb), unless --keep-flasher

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FIRMWARE="$ROOT/software/firmware"
FLASHER="$FIRMWARE/tool/flasher"

PORT=/dev/ttyUSB0
HEX=""
KEEP_FLASHER=0

while [ $# -gt 0 ]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --hex) HEX="$(realpath "$2")"; shift 2 ;;
        --keep-flasher) KEEP_FLASHER=1; shift ;;
        -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1 (--help)" >&2; exit 1 ;;
    esac
done

step() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

if [ ! -e "$PORT" ]; then
    echo "$PORT not found: is the main board plugged in? (--port)" >&2
    exit 1
fi

if [ -z "$HEX" ]; then
    step "Building the bonus firmware"
    make -C "$FIRMWARE/bonus_pcb" hex
    HEX="$FIRMWARE/bonus_pcb/build/artifacts/main.hex"
fi
[ -f "$HEX" ] || { echo "$HEX not found" >&2; exit 1; }

step "Flasher firmware on the main board ($PORT)"
make -C "$FLASHER" flash UPLOAD_DEVICE="$PORT"

step "Flashing the bonus board with $HEX"
make -C "$FLASHER" bonus HEX="$HEX" UPLOAD_DEVICE="$PORT"

if [ "$KEEP_FLASHER" = 1 ]; then
    step "Done, the flasher stays on the main board (main_pcb: make flash to put it back)"
    exit 0
fi

step "Main firmware back on the main board"
make -C "$FIRMWARE/main_pcb" flash UPLOAD_DEVICE="$PORT"

step "Done"

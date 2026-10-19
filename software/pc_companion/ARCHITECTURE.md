# Bernard PC companion: architecture

One Python package, `bernard`, for everything the PC does with the robot:
flash the boards, prepare the SD card, control the music, read the logs.
Command line first; a desktop UI (Material design) later, on the same core.

## Principles

- **The core is a library.** Boards and features are classes that send
  commands and return events (a log line, a music state, a card inserted...).
  The CLI and the future UI are thin front-ends over it: moving to a UI
  rewrites no logic.
- **One place per thing.** Opening a serial port, each protocol, calling
  avrdude: written once, used everywhere.
- **Protocols mirror the firmware headers** (`firmware/*/includes`). When a
  header changes, its Python twin changes in the same commit.
- **KISS.** Standard library and `pyserial` first; a dependency has to earn
  its place.
- **Dev tools stay out of the app** (`firmware/bonus_pcb/tools/gen_eq.py`,
  probes, ...): they are for firmware work, not for users.

## Layout

```
src/bernard/
  serial_port.py        open a port, at any rate (250000 needs a workaround on Linux)
  protocol/
    bonus_link.py       main <-> bonus frames (firmware/bonus_pcb/includes/bonus_link_protocol.h)
    main_api.py         PC <-> main UART API                      (todo, from media_api.py)
  boards/
    bonus.py            the bonus through the flasher: boot logs, commands
    main.py             the main board: ping, media, events, logs  (todo, from media_api.py)
    flasher.py          flash the main and the bonus (avrdude)
  features/
    sdcard.py           prepare and burn the raw SD card            (todo, from bonus_pcb/tools/sdcard.py)
    media_sync.py       mirror the PC player (MPRIS) on the robot   (todo, from media_api.py)
    logs.py             record / replay                             (todo)
  cli.py                `bernard <command>`
  ui/                   later: the desktop app
```

## Migration

The old scripts keep working until their part is moved, one at a time:

| Old script | Goes to | State |
|---|---|---|
| `firmware/bonus_pcb` boot logs through the flasher (picocom) | `boards/bonus.py`, `bernard console bonus` | done |
| `media_api.py` (protocol, device) | `protocol/main_api.py`, `boards/main.py` | todo |
| `media_api.py` (mpris, radar) | `features/media_sync.py`, a dev tool for the radar | todo |
| `firmware/tool/flasher/flash_bonus.py`, `scripts/flash_bonus.sh` | `boards/flasher.py`, `bernard flash` | done |
| `firmware/bonus_pcb/tools/sdcard.py` | `features/sdcard.py`, `bernard sd` | todo |

Each move: the code in the package, a CLI command, the old script removed.

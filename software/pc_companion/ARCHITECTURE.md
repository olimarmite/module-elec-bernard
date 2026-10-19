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

## UI contract (rules for the desktop UI)

The UI (Flet, `src/bernard/ui/`, design rules in [UI_DESIGN.md](UI_DESIGN.md))
is a **front-end only**. It drives the same commands a user types.

1. **No business logic in the UI.** Serial ports, protocols, D-Bus / MPRIS,
   avrdude, disk writes, network: all in the package, behind a CLI command.
   If the UI needs something new, add it to a command first, test it in
   the terminal, then call it from the UI.
2. **The UI runs commands as subprocesses**: `bernard --json <command> ...`
   (`sys.executable -m bernard --json ...`). A crash or a hang of a command
   never takes the UI down. Root is never the UI's business either: the
   commands that need it (reading and burning the card) ask for the
   administrator password themselves — on the terminal, or a graphical
   dialog (sudo askpass, zenity) when there is none (`features/sdcard.py`,
   `ensure_admin`) — and the UI never sees the password.
3. **`--json`: one JSON object per line on stdout**, nothing else on stdout
   (tool output such as make / avrdude goes to stderr). Defined in
   `src/bernard/events.py`:

   | Event | Fields | Example |
   |---|---|---|
   | `state` | `name`, then free fields | `{"event": "state", "name": "music", "status": "playing", "title": "...", "position": 42, "duration": 200}` |
   | `progress` | `progress` (0..100), `step`, optional `eta` (s) | `{"event": "progress", "progress": 42, "step": "converting 03_cascade.flac", "eta": 12}` |
   | `log` | `level` (`info`, `warn`, `debug`, `error`), `text` | `{"event": "log", "level": "info", "text": "bonus boot", "source": "bonus"}` |
   | `error` | `text`, optional `hint` | `{"event": "error", "text": "/dev/ttyUSB0 not found", "hint": "is the main board plugged in?"}` |
   | `done` | `ok` | `{"event": "done", "ok": true}`: always the last line; the exit code agrees (0 / 1) |

   New fields may be added to an event; existing ones are never renamed.
   Long-running commands (consoles, monitors) read their commands as text
   lines on stdin (`play`, `vol 120`, `quit`), the same in both modes.
4. **Without `--json`, commands stay readable in a terminal**: every
   command works alone in the CLI. Commands report through
   `events.Emitter`, never `print()`, so both modes come for free.
5. **The UI never blocks**: no synchronous subprocess, serial or file call
   in the UI thread. Use `asyncio.create_subprocess_exec` and read stdout
   line by line in a task; update the page from the events.
6. **One command at a time per serial port**: the UI greys out what would
   open a port already in use (flashing and the console both need the
   main board's port).

`--json` state today: `console bonus`, `flash`, `ports`, `main monitor` / `mpris` and
`sd devices` / `inspect` / `burn` done; the other `main` commands accept
`--json` (done event, clean errors) but report nothing as events yet;
`sd build` still prints text; `sd tags` reports with `--json` (and `--auto`,
the best names found: what the Music card page shows).

## Testing

```sh
uv run --extra ui pytest -q   # all automatic tests, < 2 s, no board needed
                              # (without --extra ui, the UI page tests are skipped)
```

- Run it after **every** change, before anything else: it is the fast loop.
  Keep it under a few seconds: no sleep, no network, no board in `tests/`.
- What to test without hardware: protocol encoding / parsing (bytes in,
  frames out), the events (`--json` lines, exit codes), file formats (SD
  image: `bernard sd build` then `inspect` on a temp file), CLI argument
  errors. Run the CLI as a subprocess (`sys.executable -m bernard --json`)
  and check the JSON lines: that is exactly what the UI will see.
- A new command or protocol change comes with its test.
- The UI: test its runner (feed it a fake command printing JSON lines) and
  keep pages thin; check the pages by hand.
- Hardware checks stay manual and short (the user plugs the boards):
  `bernard flash main`, `bernard flash bonus --keep-flasher`,
  `bernard console bonus` (expect `bonus boot`, `SD card inserted`, a music
  state), then `bernard flash main` to put the main firmware back.

## Layout

```
src/bernard/
  serial_port.py        open a port, at any rate (250000 needs a workaround on Linux)
  protocol/
    bonus_link.py       main <-> bonus frames (firmware/bonus_pcb/includes/bonus_link_protocol.h)
    main_api.py         PC <-> main UART API                      (todo, split out of boards/main.py)
  boards/
    bonus.py            the bonus through the flasher: boot logs, commands
    main.py             the main board: shell, ping, media, monitor, mpris, radar (moved as is, to split)
    flasher.py          flash the main and the bonus (avrdude)
  features/
    sdcard.py           prepare and burn the raw SD card
    media_sync.py       mirror the PC player (MPRIS) on the robot   (todo, split out of boards/main.py)
    logs.py             record / replay                             (todo)
  events.py             Emitter: human lines or JSON events (the UI contract)
  cli.py                `bernard [--json] <command>`
  ui/                   the desktop app (Flet), only a front-end (UI_DESIGN.md)
    runner.py           runs `bernard --json ...`, yields its events (tested)
    app.py              window, sidebar (face, status, Connect, pages, USB port), port lock, errors
    connection.py       the one connection (`bernard main mpris`): music, buttons, states, logs
    theme.py            tokens (colors light / dark, type, spacing) and components
    eyes.py             the robot's LED eyes: the face and status light; dot_art
    eyes.json           their frames, from software/tools/matrix-eyes-mcp
    assets/fonts/       Fraunces, Figtree, JetBrains Mono (OFL)
    pages/player.py     Player: the PC's music mirrored on the robot, a view of the connection
    pages/music.py      Music card: the SD card's songs (`bernard sd session`)
    pages/update.py     Update: flash the boards, as guided steps (`bernard flash`)
    pages/logs.py       Logs: the boards' lines from the connection, filters, search, save
tests/                  pytest, no hardware
```

## Migration

The old scripts keep working until their part is moved, one at a time:

| Old script | Goes to | State |
|---|---|---|
| `firmware/bonus_pcb` boot logs through the flasher (picocom) | `boards/bonus.py`, `bernard console bonus` | done |
| `media_api.py` | `boards/main.py`, `bernard main` | moved as is; still to split: `protocol/main_api.py`, `features/media_sync.py`, the radar as a dev tool |
| `firmware/tool/flasher/flash_bonus.py`, `scripts/flash_bonus.sh` | `boards/flasher.py`, `bernard flash` | done |
| `firmware/bonus_pcb/tools/sdcard.py` | `features/sdcard.py`, `bernard sd` | done |

Each move: the code in the package, a CLI command, the old script removed.

# Bernard PC companion

Everything the PC does with the Bernard robot, as one command: `bernard`.
Architecture and migration plan: [ARCHITECTURE.md](ARCHITECTURE.md).
The protocols it speaks: [../docs/API.md](../docs/API.md).

## Install

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```sh
uv run bernard --help
```

## Commands

`--port` (before the command) is the main board's USB, `/dev/ttyUSB0` by default.

### `bernard flash main | bonus`

Builds the firmware and flashes it (`--hex file` to flash a file instead).
The bonus is flashed through the main board: the flasher firmware goes on
the main for the time of it, then the main gets its own firmware back
(`--keep-flasher` to leave the flasher, for `console bonus`).

### `bernard console bonus`

The bonus board's console, through the main board running the flasher
firmware: the bonus is reset, its boot logs and events are printed, and
commands can be typed (`play`, `pause`, `next`, `prev`, `vol N`, `quit`).

```sh
uv run bernard flash bonus --keep-flasher   # once: the flasher stays on the main
uv run bernard console bonus [--positions]
uv run bernard flash main                    # after: the main firmware back
```

### `bernard ui`

The desktop app (Flet): `uv run --extra ui bernard ui`. One button, Connect
to Bernard, does everything: the music, the robot's buttons, the logs. The
pages: Player
(the PC's music mirrored on the robot, and its controls), Music card (the
songs on the bonus board's SD card), Update (flash the boards), Logs (the
live console of both boards). Design rules: [UI_DESIGN.md](UI_DESIGN.md).

### `bernard ports`

The USB serial ports, the robot's (its CH340) first: what `--port` takes.

### `bernard main ...`

The main board through its UART API: interactive shell (default), `ping`,
`media`, `monitor`, `mpris` (mirror the PC's player: Spotify, Firefox...),
`players`, `radar` (live view of the mmWave radar). `bernard main --help`.

### `bernard sd ...`

Prepare and burn the bonus board's SD card (raw format): interactive with a
music folder (`bernard sd ~/Music`), or `build`, `inspect`, `devices`,
`tags`, and the non interactive `burn` (what the UI uses, `--json` events):
`burn FILES --device DISK` replaces everything, `burn --device DISK --plan -`
keeps the card's tracks (a JSON list on stdin, same flow as the TUI).
The names are what the robot's screen shows: `bernard sd tags --auto FILES`
finds the best ones as the UI does (the file's tags when complete, else
Shazam / AcoustID, then MusicBrainz), and the burn plan carries the names
found or typed (`{"kind": "file", "path": ..., "meta": {"title", "artist",
"album"}}`, also on a song already on the card: only its name changes).
Needs `ffmpeg`. Reading and burning the card asks for the administrator
password when sudo has none cached (a dialog when started from the UI).
Burning erases the card. `bernard sd --help`.

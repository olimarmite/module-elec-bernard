# Bernard PC companion: UI design rules

Rules for the desktop UI, built with [Flet](https://flet.dev) (Flutter,
Material 3) in `src/bernard/ui/`. Architecture rules (no business logic,
subprocess + JSON events, never block): [ARCHITECTURE.md](ARCHITECTURE.md),
"UI contract". Read both before writing UI code.

## Who uses it

The robot's owner, not an engineer. They want to put music on the robot,
control it, update it, and understand what goes wrong. Words of the user,
never of the firmware: "Update the robot", not "flash bonus_pcb via urclock".

## Structure

- **One window, a navigation rail** (left), one page per task:
  1. **Robot**: connection, what plays (title, artist, progress bar, play /
     pause / next / previous, volume), SD card present or not.
  2. **Music**: prepare the SD card (choose files, order, tags, burn).
  3. **Update**: flash the boards (one button per board, "Update all").
  4. **Logs**: the live console, filters by source and level, save to file.
- A **status bar** at the bottom, always visible: port, connected or not,
  the command running.
- Settings (port, ...) in a dialog from the rail, not a page.

## Material 3 and style

- Material 3 components only (`ft.NavigationRail`, `ft.Card`,
  `ft.FilledButton`, `ft.ProgressBar`, `ft.SnackBar`, `ft.AlertDialog`...);
  no custom widgets when a standard one exists.
- One seed color for the theme (`ft.Theme(color_scheme_seed=...)`), light
  and dark mode following the system. Never hard-code colors: use the
  theme's color roles (`primary`, `error`, `surface_variant`...).
- Spacing on an 8 px grid; one primary action per page (`FilledButton`),
  the others `OutlinedButton` / `TextButton`.
- Icons from Material Symbols, always with a tooltip or a label.
- Text: sentence case, short, no jargon, no exclamation marks.

## Behaviour

- **Feedback within 100 ms** for any action: a pressed state, then a
  progress bar for anything longer than a second (from `progress` events;
  show `step` under the bar, `eta` when given).
- **Never freeze.** Everything runs in background tasks (see the UI
  contract); the window keeps responding while flashing or burning.
- **Disable, don't hide**: an action that cannot run now (no board, port
  busy) is greyed out with a tooltip saying why.
- **Errors**: from `error` events, in plain words with the `hint` as the
  next step, in a dialog for a failed task, a snackbar for a minor one.
  Raw details (stderr) available behind "Show details", never in front.
- **Destructive actions confirm**: burning the SD card names the disk and
  its size and asks to confirm; nothing destructive on a single click.
- **State comes from the robot**: the UI shows the last `state` event, it
  does not guess (pressing play shows "playing" only when the robot says so).
- **Long tasks can be cancelled** (terminate the subprocess), and the UI
  says what state it left (e.g. "the main board still runs the flasher:
  Update to restore it").
- Keyboard: every action reachable with Tab; space = play / pause on the
  Robot page.

## Code

- `src/bernard/ui/app.py`: `ft.app(main)`, the rail, the pages;
  `ui/runner.py`: runs a `bernard --json` command and yields events; one
  file per page in `ui/pages/`.
- A page only: lays out controls, starts commands through the runner,
  updates controls from events. If a page computes something about the
  robot, it belongs in the package instead.
- Launch: `uv run bernard ui` (to add in `cli.py`); Flet as a dependency
  only of the UI (optional group), so the CLI stays light.

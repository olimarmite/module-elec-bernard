# Bernard PC companion: UI design rules

Rules for the desktop UI, built with [Flet](https://flet.dev) (Flutter) in
`src/bernard/ui/`. Architecture rules (no business logic, subprocess + JSON
events, never block): [ARCHITECTURE.md](ARCHITECTURE.md), "UI contract".
Read both before writing UI code.

## Who uses it

The robot's owner, not an engineer. They want to see their music on the
robot, put songs on its card, update it, and understand what goes wrong.
Words of the user, never of the firmware: "Update the bonus board", not
"flash bonus_pcb via urclock".

## The idea: the app is Bernard

- **The eyes are the face and the status light.** The sidebar shows the
  robot's own LED animations (`ui/eyes.py`, frames from
  `software/tools/matrix-eyes-mcp`), white LEDs on the dark diffuser, unlit
  LEDs faintly visible like on the real matrix. They say what the app does:

  | Mood / reaction | When |
  |---|---|
  | `idle` (blinks) | nothing running, or the music is paused |
  | `happy` | the PC's music plays on the robot |
  | `busy` (looks left, right) | connecting, reading or writing the card, updating |
  | `sad` | something failed (until the dialog is closed) |
  | `asleep` | no USB port found |
  | `smile`, `heart`, `next`, `prev` | the app opens, a task succeeded, a track skip |

  The eyes are never the only sign: the line under "Bernard" says the same
  in words (`App.activity(text, mood)`).
- **Warm paper, not a dashboard.** Surfaces are the cream of a desk object;
  cards are lighter than the page (raised = lighter), with a soft shadow and
  no border. Dark mode is designed, not inverted: warm charcoal, cards
  lighter than the page.
- **Amber is the robot's top light**, kept for the one primary action of a
  page, what is live (progress, the selected page's icon) and nothing else.
- **The LED dots are the illustration language**: empty states draw in the
  same dots (`eyes.dot_art`: the note on the Player, the SD card on Music
  card). No stock illustrations, no emoji.

## Tokens (`ui/theme.py`, the only place for values)

- **Type**: Fraunces Soft SemiBold for titles and the one big line of a page
  (`title`, `display`); Figtree for the interface (`body`, `heading`,
  `muted`, Medium / SemiBold / Bold as separate families); JetBrains Mono
  for times, counts, ports and logs (`mono`: Flet has no tabular figures).
  Fonts are bundled in `ui/assets/fonts` with their OFL licenses (static
  instances: Flutter does not apply weights to variable fonts).
- **Colors**: two `ColorScheme`s (`LIGHT`, `DARK`). Pages use the theme roles
  (`ft.Colors.PRIMARY`, `SURFACE_CONTAINER`, `ON_SURFACE_VARIANT`...), never
  hex values; the exceptions are the always-dark face and console
  (`theme.FACE`, `LED_ON`, `LED_OFF`, the console inks in `pages/logs.py`).
  Every text pair is >= 4.5:1, every control >= 3:1, in both modes: check a
  new color before using it.
- **Spacing**: 4 px base (`S1` 4 · `S2` 8 · `S3` 12 · `S4` 16 · `S6` 24 ·
  `S8` 32 · `S12` 48). Space says what belongs together.
- **Radii by purpose**: chips 8, rows 12, cards 18, the face 22, buttons
  pills.
- **Motion**: short and eased (`FAST` 140 ms, `MEDIUM_MOTION` 220 ms). The
  eyes are the only thing that moves on its own.

## Components (use these, not raw Material ones)

`theme.card`, `well`, `page_header`, `primary_button` (one per page, amber
pill), `secondary_button` (outlined pill), `quiet_button` (text), `chip`
(filter, check mark shows the state), `tag`, `clock`. Material controls
(Slider, ProgressBar `year_2023=True`, Dropdown, Switch, RadioGroup,
ReorderableListView, dialogs) take the theme; style them with roles only.

## Structure

- **One window, a sidebar**: the face, "Bernard" and what it is doing, the
  one **Connect to Bernard** button, the pages (Ctrl+1..4), the USB port at
  the bottom (`bernard ports`; the robot's CH340 is picked when it is there).
- **One button connects, and it does everything** (`ui/connection.py`): one
  `bernard main mpris` command for the whole app brings the PC's music to the
  robot, the robot's buttons to the PC's player, its states (the music, the
  SD card) to the Player and every board line to the Logs. The pages never
  start their own robot command, and never repeat the button.
  1. **Player**: a view of the connection: cover, title, artist, progress,
     transport, volume. The page that matters most: it opens first.
  2. **Music card**: the songs of the bonus board's card, reorder by the
     handle, add, remove, rename, write. The names are what Bernard's screen
     shows: every new song is looked up at once (`sd tags --auto`, one at a
     time in the background), each row says where its names come from and
     flags those to check (a file name, an unsure Shazam, no artist), the
     pencil changes them or looks them up again, and Write waits for the
     lookups.
  3. **Update**: what to update, then the steps in the user's words, ticked
     as the command reports them.
  4. **Logs**: a view of the connection: the console of both boards, filter
     chips, search, follow, save.
- Each page: a header (title, one-line subtitle, the primary action on the
  right), then its content.

## Behaviour

- **Feedback within 100 ms** for any action: a pressed state, then a
  progress bar for anything longer than a second (from `progress` events;
  the step in plain words, `eta` when given).
- **Never freeze.** Everything runs in background tasks (see the UI
  contract); the window keeps responding while updating or writing.
- **One port, shared without friction**: what holds the port says how to
  stop it (`app.acquire(title, stop=...)`), and a task that needs it calls
  `app.take_port()`. An update pauses the connection (the line under its
  button says so), and connects again after a successful update. Only an
  update cannot be taken over.
- **Disable, don't hide, and say why, in words next to the control**: a
  disabled button shows no tooltip, so the reason is written under it
  ("Wait: updating the robot.", "Nothing changed yet"). The port lock tells
  every page (`page.port_changed()`).
- **Errors**: from `error` events, in a dialog for a failed task: what went
  wrong, the `hint` as the next step, the raw stderr behind "Show details",
  never in front. The eyes go sad until it is closed.
- **Destructive actions confirm**: writing the card names the disk, its
  model and size, says what changes, and says in the error color when
  everything on it is erased. Nothing destructive on a single click.
- **State comes from the robot**: the UI shows the last `state` event, it
  does not guess (play shows "playing" only when the command says so; the
  volume slider follows the player unless it is being held).
- **Long tasks can be cancelled** (the whole process group), and the UI says
  what state it left ("the main board may still be the relay: update again").
- **Empty states are designed**: what is missing, and the one thing to do
  about it.
- Keyboard: every action reachable with Tab; Space = play / pause on the
  Player; Ctrl+1..4 = the pages.
- Copy: sentence case, short, active, no jargon, no exclamation marks, no
  "Submit" or "OK": buttons name the action ("Write to the card").

## Code

- `ui/app.py`: the window, the sidebar, the port lock, `activity` / `react`,
  errors and notices; `ui/runner.py`: runs a `bernard --json` command and
  yields its events; `ui/theme.py`: tokens and components; `ui/eyes.py`:
  the eyes and `dot_art`; one file per page in `ui/pages/`.
- A page only: lays out controls, starts commands through the runner,
  updates controls from events. If a page computes something about the
  robot, it belongs in the package instead.
- Pages update only when shown (`refresh()`), and survive the window closing
  under a running command (`app.gone()`).
- Check a UI change by looking at it, in both themes: `uv run --extra ui
  bernard ui`. Page logic is tested without a window (`tests/test_pages.py`,
  `tests/test_music_page.py`).
- Launch: `uv run --extra ui bernard ui`; Flet is a dependency of the UI only
  (optional group), so the CLI stays light.

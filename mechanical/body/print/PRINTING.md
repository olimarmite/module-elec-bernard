# Printing the cube (Bambu Lab)

Every file here is already in its print orientation, sitting on the plate. Drag the `.3mf`
(or `.stl`) into Bambu Studio / OrcaSlicer and **don't rotate it**. **Supports: off.**
All parts fit the 256 mm plate of the X1/P1.

Checked in OrcaSlicer 2.4.2 (P1S 0.4, 0.20 mm Standard, Bambu PLA Basic) with **auto
supports ON**: no part gets any support, except a single 4 mm line on the first layer of the
wire plate (where the V exit groove meets the ladder), which is negligible. Re-run: `sh print/orca_check/check_supports.sh`

| File | Qty | Filament | On the plate | Orca time |
|---|---|---|---|---|
| part1_base | 1 | PLA **black** | floor down | 2 h 10 — **PRINTED 2026-09-23, frozen** |
| part2_diffuser | 1 | PLA white | skin (visible face) down, rim up | 25 min — **PRINTED 2026-09-24 (0.6 mm skin), frozen** |
| part3_wire_plate | 1 | **transparent** (PETG/PLA) | flat, grooves up | 44 min — **PRINTED 2026-09-24 in white (too diffusing), frozen: reprint the same file in transparent** |
| part4a_front | 1 | PLA white | outer face down | 1 h 13 — **PRINTED 2026-09-27, frozen** |
| part4b_back | 1 | PLA white | outer face down | 36 min |
| part4c_left | 1 | PLA white | outer face down | 51 min — **PRINTED 2026-09-29, frozen** |
| part4d_right | 1 | PLA white | outer face down | 51 min — **PRINTED 2026-10-02, frozen** |
| part4e_top | 1 | PLA white | flat, top face up (4 pins up) | 20 min — **PRINTED 2026-09-27, frozen** |
| part4g_rib (servo mount) | 1 | PLA white | lying on its front face | 11 min — **PRINTED 2026-09-27, frozen** |
| part5_side_panel | 3 | PLA, any colour | outer face down | 1 h 17 each |
| part5_front_panel | 1 | PLA **white** (eyes glow through a 0.6 mm skin) | outer face down | 1 h 17 |

The body is 6 flat plates: nothing overhangs, the only bridges are the tiny ceilings of the
magnet pockets and the eye window tops (32 mm).
Holes: vertical in the print = hexagonal (magnet pockets, pin holes); lying horizontal in the
print = 45 deg diamonds (screw pilots in the posts, servo screws), so nothing needs support.

## V2 (2026-10-02)
All in `print/` (Orca 2.4.2, auto supports on). Screw heads sit in counterbores (lamages Ø6.8 x 2.3) and the
panel magnets stick into soft recesses (Ø5.4 x 1.4) of the body plates' outer faces: the front /
back / side plates and the servo mount then need a few small supports in Orca (or print them with
supports off: the counterbore floors are small bridges). Every other V2 part: no support.

| File | Qty | Filament | On the plate | Orca time |
|---|---|---|---|---|
| part1_base_v2 (LED tray = top frame) | 1 | PLA **white** | floor down | 2 h 18 |
| part2_diffuser_v2 | 1 | PLA white | skin down, rim up | 25 min |
| part3_wire_plate_v2 | 1 | **transparent** PETG / PLA | flat, grooves up | 25 min |
| part4a_front_v2 | 1 | PLA white | outer face down | 1 h 12 |
| part4b_back_v2 | 1 | PLA white | outer face down | 36 min |
| part4c_left_v2 / part4d_right_v2 | 1 + 1 | PLA white | outer face down | 50 min each |
| part4g_rib_v2 | 1 | PLA white | lying on its servo face | 12 min |
| part5_side_panel / part5_front_panel | 3 + 1 | any / white | outer face down | 1 h 03 each |

V2 screws (M3 with a flat 2 mm head, Ø ~6.4): 8 front / back plates into the posts (z 12, 70),
4 LED tray from below, up through the post top blocks into its 5 mm floor (M3 x 8), 2 servo mount
from below into the tray floor (M3 x 8).
Assembly: body plates screwed together; servo on its mount, mount under the tray floor (2 pins +
2 screws from below, tray upside down on the table); tray on the body (4 screws from below, a
straight screwdriver from the bottom of the body); wire plate, diffuser, panels. The tray (with
the servo) comes off from inside, the diffuser stays on it.

## Printed parts are frozen
`frozen.json` lists the parts already printed with the sha256 of their files. Their scripts
and `print_export.py` no longer rewrite them, `python3 frozen.py` checks them, and the git
pre-commit hook (`tools/pre-commit`) refuses any commit that changes them. To change a
printed part, make a new version (e.g. `part1_base_v2.py`).

## Suggested settings
- 0.4 mm nozzle, 0.2 mm layers, 3 walls, 15 % gyroid infill.
- Panels (2 mm): **100 % infill** (or 4+ walls) so the thin skin lights evenly, with no
  infill pattern showing through. Diffuser: its skin is only 0.6 mm (3 layers, all solid);
  thicker = more diffusion: `SKIN` in part2_diffuser.py.
- Elephant foot compensation on (default 0.15 mm): mitred panel edges and eye windows use it.
- Panels are decorative skins: print extra ones in other colours, or design accessories
  (glasses, mouth...) onto a copy of part5. They only need the 6 magnet pockets and the top lip.

## Before a full print
- Print a **test cut of one eye window** with its 4 flexible beams: the matrix (32 mm) should
  push in with light force and stay. Tighter: raise `BUMP_IN` (0.35) in part4_body.py;
  looser: lower it.
- Snap lips on the LED channels (0.5 mm): if too tight, lower `LIP_OVER` in part1_base.py.

## Assembly
1. Magnets: press the 6x3 mm magnets into the **hexagonal** pockets of the body plates
   **from the inside** (6.1 mm across flats: the flats grip the 6 mm magnet, glue optional),
   then a 6x1 mm magnet in each panel's hex pocket, checking the polarity against its partner.
2. Eyes: push each MAX7219 matrix into its window from the inside until the LED face is flush
   with the plate front (put the plate face down on the table and press).
   Cheeks: solder the wires on the segment pads first, then press the segment (LED first)
   between its 2 clips until it clicks.
   Touch board (kicad_capacitive_touch): 4 x M2.5 x 5 self-tapping screws on the 4 standoffs
   between the eyes, components towards the inside. Do it BEFORE the top frame: once the
   frame and its servo are in, the servo blocks the screwdriver for the 2 upper screws. Solder the touch wire, coming out of the
   hex hole, on the back pad of the ELECTRODE pin (7 mm away).
3. Screw the side plates to the front and back plates (12 x M3 x 8 countersunk, from the
   outside, into the posts). On the table: servo on the mount (2 x M2 from the servo kit),
   press the mount's 2 diamond pins into the square holes under the frame cross bar, then
   2 x M3 x 8 from BELOW, through the 2 thin side platforms (2 mm hex key): the servo can later be
   removed from inside the body without taking the LED tray off, then put the top frame on the post tops: the 2 left post pins go into its
   screw holes, 2 x M3 x 8 countersunk into the right posts.
4. Light panel pressed onto the 4 frame pins (crush ribs: it holds by itself, pull to remove),
   panels on the magnets.

## Touch wire route (kept away from the LED strips)
Lay the enamelled wire in the zig-zag grooves of the wire plate (a dot of CA glue every
3-4 cm keeps it in: only the rim of the thin diffuser presses, at the plate edge), then out along the exit
groove to the FRONT edge (x = 80), over the front wall of the black LED tray through its
slot, and down the groove on the OUTER face of that wall (4 mm of black wall between the
wire and the LEDs), then down the groove of the top frame rim and of the body front plate,
and into the body through the hex hole just under the top frame. The front panel covers and
holds the wire all along. Never route it between the LED rows: the SK9822 clock/data lines
would couple into it.

## Hardware
- 48 x magnets 5 x 3 mm: 24 in the body (the printed front and left plates have 6.1 mm
  pockets: a drop of CA glue), 24 in the 3.9 mm panels.
- 15 x M3 countersunk (x 8, longer fits too): 11 front / back plates into the corner posts (the pilots go through the
  post: longer screws fit too, up to M3 x 20 checked),
  2 servo mount, screwed from below into the frame cross bar. 2 top frame into the right post
  tops (20 mm pilots: M3 x 8 up to M3 x 20; the front plate's top right hole stays empty) (the left posts have pins in the frame holes instead: they hold poorly).
- SG90 servo + 2 x M2 screws (from the servo kit).
- 2 x MAX7219 8x8 modules (32 mm), 1 x SD card reader.
- Cheeks: 2 x 1-LED segments cut from the SK9822 5050 strip (cut on the pads, 16.7 x 12 mm),
  LED facing the front: they clip into the front plate (2 clips each), wires on the end pads.
- 4 x M3 self-tapping screws (body to the future base, at most 8 mm into the posts: the
  plate screws cross the posts at z 12).
- 4 x M2.5 x 5 self-tapping screws (touch board: x 6 would go 0.9 mm past the standoff pilot).
- Screw type: countersunk M3 x 8 = DIN 7991 / ISO 10642 (hex socket) machine screws tap
  themselves into the 2.5 mm pilots in PLA (or plastic screws, "vis pour thermoplastique"
  3 x 8 countersunk). Checked: every screw ends inside its pilot,
  countersunk heads sit 0.2-0.45 mm below the surface (under the panels).

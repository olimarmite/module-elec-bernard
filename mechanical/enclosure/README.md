# Speaker enclosure (Dayton ND91-4)

The sealed enclosure of the bonus board's speaker, a Dayton Audio ND91-4
(3.5" full range, 4 Ω, 30 W). The firmware's speaker protection is computed
for this box (`software/firmware/bonus_pcb/tools/gen_eq.py`).

Current design: **rev D**, a one-piece sealed "stadium" box (0.629 L net,
fc 128 Hz, Qtc 0.71) and a 10 mm spacer frame, printed without support.
Details, printing and the corrections after the first print:
[design/revD/README.md](design/revD/README.md). Why a sealed box:
[design/shapes/README.md](design/shapes/README.md).

## Files

| Path | What |
|---|---|
| `design/revD/` | the parts (`.stl`, `.step`, `.FCStd`), `build_revD.py` (FreeCAD, parametric), checks and simulations, renders |
| `design/sim1d/` | 1D acoustic model (impedance, response), validated against the measurements |
| `design/compact_bernard/` | FDTD acoustic simulation core (`fdtd_core.py`, C kernel compiled on first use) |
| `design/airpath_check.py`, `design/printability_check.py` | air path topology and printability checks on the STL |
| `ND91-4_data/` | measurements of the driver (impedance `.zma`, responses `.frd`, Thiele-Small `TEXT/`) |

Older revisions (A, B, C, compact) stay outside this repository.

## Driver documents (not in the repository)

From Dayton Audio's website (daytonaudio.com), product page of the ND91-4
(part number 290-224):

- specification sheet and Klippel test results (PDF);
- 3D model (STEP): `design/revD/verify_revD.py` expects it at
  `ND91-8_and_-4_3D_FIles/ND91-8 and -4.step` in this folder.

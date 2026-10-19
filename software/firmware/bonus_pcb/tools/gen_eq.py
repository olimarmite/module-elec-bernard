#!/usr/bin/env python3
"""Fixed EQ of the TAS5805M for the Dayton ND91-4 in the sealed box rev D.

Writes includes/speaker_eq.h (committed): 3 fixed biquads and the bass
shelf table, TAS layout (b0 b1 b2 -a1 -a2, signed Q5.27, MSB first). Run
again after a change (the shelf table summary goes to stderr):
    python3 tools/gen_eq.py > includes/speaker_eq.h

Box rev D: 0.629 L net, fc 128 Hz, Qtc 0.71 (freecad enceinte_enclosure revD).
  BQ1 high-pass 35 Hz Q 0.707: keeps the cone out of the sub-bass
  BQ2 Linkwitz transform 128 Hz Q 0.709 -> 70 Hz Q 0.707 (+8.7 dB at most)
  BQ3 low-pass 17 kHz Q 0.707
  BQ4 bass shelf 100 Hz following the volume: for each DIG_VOL step, the
      largest gain (-12..+4 dB, can be a cut) such that a full scale sine at
      ANY frequency keeps the cone under 80 % of Xmax, through the exact
      digital filters and the driver's Thiele-Small model in the box
Values from the previous firmware (git 015c2bd, tools/gen_dsp.py).
"""
import cmath
import math
import sys

FS = 16e6 / 64 / 6  # I2S_SAMPLE_RATE: 41 667 Hz
VOLUME_0DB = 0x30   # DIG_VOL raw, 0.5 dB per step, lower = louder
FS_VPK = 29.5 * 10 ** (-0x13 / 40)  # speaker volts peak at full scale: AGAIN 0x13 (speaker.h)

# Dayton ND91-4, Thiele-Small from its DATS measurement (SI units), sealed box rev D
RE, LE, BL, MMS, CMS, QMS, XMAX, SD = 4.28, 0.832e-3, 4.59, 4.8e-3, 0.96e-3, 4.24, 4.6e-3, 30.4e-4
BOX_M3 = 0.629e-3
RHO, C = 1.18, 343.0

SHELF_HZ = 100
SHELF_MIN_X2, SHELF_MAX_X2 = -24, 8  # gain in 0.5 dB steps: -12..+4 dB
XMAX_FRAC = 0.8


def bilinear(bs, as_, f_warp):
    """Analog biquad (s^2, s, 1 coefficients) -> digital, prewarped at f_warp."""
    k = 2 * math.pi * f_warp / math.tan(math.pi * f_warp / FS)
    b = [bs[0] * k * k + bs[1] * k + bs[2], 2 * (bs[2] - bs[0] * k * k), bs[0] * k * k - bs[1] * k + bs[2]]
    a = [as_[0] * k * k + as_[1] * k + as_[2], 2 * (as_[2] - as_[0] * k * k), as_[0] * k * k - as_[1] * k + as_[2]]
    return [v / a[0] for v in b], [v / a[0] for v in a]


def w(f):
    return 2 * math.pi * f


def highpass(fc, q):
    return bilinear((1, 0, 0), (1, w(fc) / q, w(fc) ** 2), fc)


def lowpass(fc, q):
    return bilinear((0, 0, w(fc) ** 2), (1, w(fc) / q, w(fc) ** 2), fc)


def linkwitz(f0, q0, fp, qp):
    """Sealed box (f0, q0) -> target (fp, qp), unity gain at high frequency."""
    return bilinear((1, w(f0) / q0, w(f0) ** 2), (1, w(fp) / qp, w(fp) ** 2), fp)


def low_shelf(fc, gain_db):
    """RBJ cookbook low shelf, slope 1."""
    a = 10 ** (gain_db / 40)
    wc = w(fc) / FS
    cw = math.cos(wc)
    sa = 2 * math.sqrt(a) * math.sin(wc) / (2 * 0.7071067811865476)
    b = [a * ((a + 1) - (a - 1) * cw + sa), 2 * a * ((a - 1) - (a + 1) * cw), a * ((a + 1) - (a - 1) * cw - sa)]
    den = [(a + 1) + (a - 1) * cw + sa, -2 * ((a - 1) + (a + 1) * cw), (a + 1) + (a - 1) * cw - sa]
    return [v / den[0] for v in b], [v / den[0] for v in den]


UNITY = ([1.0, 0.0, 0.0], [1.0, 0.0, 0.0])


def response(biquads, f):
    z = cmath.exp(-2j * math.pi * f / FS)
    h = 1
    for b, a in biquads:
        h *= (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return abs(h)


def excursion(f, vpk):
    """Cone excursion (m peak) for vpk volts at f, in the sealed box."""
    cab = BOX_M3 / (RHO * C * C * SD * SD)  # box air spring, as a compliance
    cm = CMS * cab / (CMS + cab)
    rms = (1 / math.sqrt(MMS * CMS)) * MMS / QMS  # suspension losses: free air Fs
    jw = 2j * math.pi * f
    zm = rms + jw * MMS + 1 / (jw * cm)
    v = BL / (RE + jw * LE + BL ** 2 / zm) / zm
    return abs(v / jw) * vpk


def tas_bytes(bq):
    b, a = bq
    out = []
    for v in (b[0], b[1], b[2], -a[1], -a[2]):
        assert -16 <= v < 16, f"coefficient {v} out of the Q5.27 range"
        word = round(v * (1 << 27)) & 0xFFFFFFFF
        out += [word >> 24, (word >> 16) & 0xFF, (word >> 8) & 0xFF, word & 0xFF]
    return out


BIQUADS = [
    ("high-pass 35 Hz", highpass(35, 0.70710678)),
    ("Linkwitz 128 Hz Q 0.709 -> 70 Hz Q 0.707", linkwitz(128.1, 0.709, 70, 0.707)),
    ("low-pass 17 kHz", lowpass(17000, 0.70710678)),
]
FIXED = [bq for _, bq in BIQUADS]

# Bass shelf table: largest gain per DIG_VOL step, from 0 dB down until the
# most boost is safe (quieter: the last entry)
FREQS = [10 * 1.02 ** k for k in range(int(math.log(2000 / 10) / math.log(1.02)))]


def worst(vpk, gain_x2):
    chain = FIXED + [low_shelf(SHELF_HZ, gain_x2 / 2)]
    return max(excursion(f, vpk * response(chain, f)) for f in FREQS)


table = []
loudest = VOLUME_0DB  # louder than this: over the limit even with the most cut
raw = VOLUME_0DB
while True:
    vpk = FS_VPK * 10 ** (-(raw - VOLUME_0DB) / 40)
    g = SHELF_MIN_X2
    if worst(vpk, g) > XMAX_FRAC * XMAX:
        loudest = raw + 1
    while g < SHELF_MAX_X2 and worst(vpk, g + 1) <= XMAX_FRAC * XMAX:
        g += 1
    table.append(g)
    if g == SHELF_MAX_X2:
        break
    raw += 1

shelves = [UNITY if g == 0 else low_shelf(SHELF_HZ, g / 2) for g in range(SHELF_MIN_X2, SHELF_MAX_X2 + 1)]


def row(bq):
    return "    {" + ", ".join(f"0x{v:02X}" for v in tas_bytes(bq)) + "},"


print("/* Generated by tools/gen_eq.py, do not edit. ND91-4 in the sealed box rev D,")
print(f" * fs {FS:.0f} Hz, {FS_VPK:.2f} V peak at full scale. TAS biquad layout:")
print(" * b0 b1 b2 -a1 -a2, Q5.27, MSB first. */")
print("#ifndef SPEAKER_EQ_H\n#define SPEAKER_EQ_H\n\n#include <avr/pgmspace.h>\n#include <stdint.h>\n")
print(f"#define SPEAKER_EQ_COUNT {len(BIQUADS)} // BQ1..BQ3, fixed\n")
print("static const uint8_t speakerEq[SPEAKER_EQ_COUNT][20] PROGMEM = {")
for name, bq in BIQUADS:
    print(f"    // {name}")
    print(row(bq))
print("};\n")
print(f"/* BQ4: bass shelf {SHELF_HZ} Hz following the volume. Cone under {XMAX_FRAC * 100:.0f} % of Xmax")
print(" * for a full scale sine at any frequency. */")
print(f"#define SPEAKER_SHELF_BQ {len(BIQUADS)}")
print(f"#define SPEAKER_SHELF_MIN_X2 {SHELF_MIN_X2} // {SHELF_MIN_X2 / 2:+.1f} dB")
print(f"#define SPEAKER_SHELF_TABLE_LEN {len(table)}")
print(f"#define SPEAKER_SHELF_VOLUME_LOUDEST 0x{loudest:02X} // louder: over the limit even with the most cut\n")
print(f"// Shelf gain (0.5 dB steps) at DIG_VOL 0x{VOLUME_0DB:02X} + index; quieter: the last entry")
print("static const int8_t speakerShelfGainX2[SPEAKER_SHELF_TABLE_LEN] PROGMEM = {")
print("    " + ", ".join(str(v) for v in table))
print("};\n")
print(f"// Shelf biquad for gain SPEAKER_SHELF_MIN_X2 + index")
print(f"static const uint8_t speakerShelf[{len(shelves)}][20] PROGMEM = {{")
for i, bq in enumerate(shelves):
    print(row(bq)[:-1] + f", // {(SHELF_MIN_X2 + i) / 2:+.1f} dB")
print("};\n\n#endif")

steps = ", ".join(f"{-i / 2:+.0f} dB: {g / 2:+.1f}" for i, g in enumerate(table) if i % 4 == 0)
print(f"shelf per volume: {steps}; loudest 0x{loudest:02X}", file=sys.stderr)

#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Generate the TAS5805M DSP setup for the speaker profile (build time).

Output: a C header with
  - the 3 fixed EQ biquads (BQ1..BQ3): Butterworth high-pass sections, an
    optional Linkwitz transform (sealed box), an optional low-pass, padded
    with unity
  - the bass shelf table (BQ4): for each DIG_VOL step, the largest shelf
    gain (can be negative = bass cut) such that a full scale sine at ANY
    frequency keeps the cone under `xmax_frac` * Xmax, through the exact
    digital filters the TAS runs and the driver's Thiele-Small model,
    in free air or in a sealed box of volume `vb`
  - the shelf biquad bytes for every gain step
Every coefficient is computed here: the AVR only copies bytes.

Also writes `<out>.expect` (frequency responses the firmware must produce),
used by the simavr bench to check the bytes written to the chip.
"""
import argparse
import cmath
import math

VOLUME_0DB = 0x30  # DIG_VOL raw, 0.5 dB per step
RHO, C = 1.18, 343.0


def bilinear(bs, as_, f_warp, fs):
    """Analog biquad (s^2, s, 1 coefficients) -> digital, prewarped at f_warp."""
    k = 2 * math.pi * f_warp / math.tan(math.pi * f_warp / fs)
    b0, b1, b2 = bs
    a0, a1, a2 = as_
    b = [b0 * k * k + b1 * k + b2, 2 * (b2 - b0 * k * k), b0 * k * k - b1 * k + b2]
    a = [a0 * k * k + a1 * k + a2, 2 * (a2 - a0 * k * k), a0 * k * k - a1 * k + a2]
    return [v / a[0] for v in b], [v / a[0] for v in a]


def w(f):
    return 2 * math.pi * f


def highpass(fc, q, fs):
    return bilinear((1, 0, 0), (1, w(fc) / q, w(fc) ** 2), fc, fs)


def lowpass(fc, q, fs):
    return bilinear((0, 0, w(fc) ** 2), (1, w(fc) / q, w(fc) ** 2), fc, fs)


def linkwitz(f0, q0, fp, qp, fs):
    """Sealed box (f0, q0) -> target (fp, qp), unity gain at high frequency."""
    return bilinear((1, w(f0) / q0, w(f0) ** 2), (1, w(fp) / qp, w(fp) ** 2), fp, fs)


def low_shelf(fc, gain_db, fs):
    """RBJ cookbook low shelf, slope 1."""
    a = 10 ** (gain_db / 40)
    wc = w(fc) / fs
    cw = math.cos(wc)
    sa = 2 * math.sqrt(a) * math.sin(wc) / (2 * 0.7071067811865476)
    b = [a * ((a + 1) - (a - 1) * cw + sa), 2 * a * ((a - 1) - (a + 1) * cw), a * ((a + 1) - (a - 1) * cw - sa)]
    den = [(a + 1) + (a - 1) * cw + sa, -2 * ((a - 1) + (a + 1) * cw), (a + 1) + (a - 1) * cw - sa]
    return [v / den[0] for v in b], [v / den[0] for v in den]


UNITY = ([1.0, 0.0, 0.0], [1.0, 0.0, 0.0])


def response(biquads, f, fs):
    z = cmath.exp(-2j * math.pi * f / fs)
    h = 1
    for b, a in biquads:
        h *= (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return abs(h)


def tas_bytes(bq):
    """TAS biquad layout: b0 b1 b2 -a1 -a2, signed 5.27 fixed point, MSB first."""
    b, a = bq
    out = []
    for v in (b[0], b[1], b[2], -a[1], -a[2]):
        if not -16 <= v < 16:
            raise SystemExit(f"coefficient {v} out of the 5.27 range")
        word = round(v * (1 << 27)) & 0xFFFFFFFF
        out += [(word >> 24) & 0xFF, (word >> 16) & 0xFF, (word >> 8) & 0xFF, word & 0xFF]
    return out


class Driver:
    """Thiele-Small model, free air (vb = 0) or sealed box of vb m^3."""

    def __init__(self, a):
        self.re, self.le, self.bl, self.mms = a.re, a.le, a.bl, a.mms
        cms = a.cms
        if a.vb > 0:
            cab = a.vb * 1e-3 / (RHO * C * C * a.sd * a.sd)  # box air spring, as a compliance
            cms = cms * cab / (cms + cab)
        self.cm = cms
        self.rms = (1 / math.sqrt(a.mms * a.cms)) * a.mms / a.qms  # suspension losses: free air Fs

    def _velocity(self, f, le=True):
        jw = 2j * math.pi * f
        zm = self.rms + jw * self.mms + 1 / (jw * self.cm)
        return self.bl / (self.re + (jw * self.le if le else 0) + self.bl ** 2 / zm) / zm, jw

    def excursion(self, f, vpk):
        v, jw = self._velocity(f)
        return abs(v / jw) * vpk

    def acceleration(self, f):  # bass response shape (Le ignored: only matters in the treble)
        v, jw = self._velocity(f, le=False)
        return abs(v * jw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--rate", type=float, required=True, help="I2S sample rate")
    ap.add_argument("--fs-vpk", type=float, required=True, help="speaker volts peak at full scale, 0 dB volume")
    ap.add_argument("--hpf", type=float, default=0)
    ap.add_argument("--hpf-order", type=int, default=2, choices=(2, 4))
    ap.add_argument("--lpf", type=float, default=0)
    ap.add_argument("--lt", type=float, nargs=4, metavar=("F0", "Q0", "FP", "QP"),
                    help="Linkwitz transform: sealed box f0/Q0 -> target fp/Qp")
    ap.add_argument("--vb", type=float, default=0, help="sealed box net volume (litres), 0 = free air")
    ap.add_argument("--shelf", type=float, default=150, help="bass shelf corner (Hz)")
    ap.add_argument("--max-db", type=float, default=8, help="most bass boost (quiet)")
    ap.add_argument("--min-db", type=float, default=0, help="most bass cut (loud), negative")
    ap.add_argument("--xmax-frac", type=float, default=0.8)
    for p in ("re", "le", "bl", "mms", "cms", "qms", "xmax", "sd"):
        ap.add_argument(f"--{p}", type=float, default=0)
    args = ap.parse_args()
    fs = args.rate

    # fixed biquads BQ1..BQ3
    fixed = []
    if args.hpf > 0:
        qs = (0.54119610, 1.30656296) if args.hpf_order == 4 else (0.70710678,)
        fixed += [highpass(args.hpf, q, fs) for q in qs]
    if args.lt:
        fixed.append(linkwitz(*args.lt, fs))
    if args.lpf > 0:
        if args.lpf >= fs / 2:
            raise SystemExit("low-pass must be below fs / 2")
        fixed.append(lowpass(args.lpf, 0.70710678, fs))
    if len(fixed) > 3:
        raise SystemExit("more than 3 fixed biquads (BQ4 is the bass shelf)")
    fixed += [UNITY] * (3 - len(fixed))

    # bass shelf table
    enabled = args.xmax > 0 and args.bl > 0
    drv = Driver(args) if enabled else None
    freqs = [10 * 1.02 ** k for k in range(int(math.log(2000 / 10) / math.log(1.02)))]
    limit = args.xmax_frac * args.xmax
    lo_x2, hi_x2 = (round(args.min_db * 2), round(args.max_db * 2)) if enabled else (0, 0)

    def worst(vpk, g_x2):
        chain = fixed + [low_shelf(args.shelf, g_x2 / 2, fs)]
        return max(drv.excursion(f, vpk * response(chain, f, fs)) for f in freqs)

    table = []
    loudest_ok = VOLUME_0DB  # quietest volume where even the most bass cut is not enough
    if enabled:
        raw = VOLUME_0DB
        while True:
            vpk = args.fs_vpk * 10 ** (-(raw - VOLUME_0DB) / 40)
            g = lo_x2
            if worst(vpk, g) > limit:
                loudest_ok = raw + 1  # too loud even with the most bass cut: the firmware caps the volume
            while g < hi_x2 and worst(vpk, g + 1) <= limit:
                g += 1
            table.append(g)
            if g == hi_x2:
                break
            raw += 1
    else:
        table = [0]

    shelves = [UNITY if g == 0 else low_shelf(args.shelf, g / 2, fs) for g in range(lo_x2, hi_x2 + 1)]

    with open(args.out, "w") as out:
        out.write("/* Generated by tools/gen_dsp.py from the speaker profile, do not edit. */\n")
        out.write("#ifndef DSP_GEN_H\n#define DSP_GEN_H\n\n#include <avr/pgmspace.h>\n#include <stdint.h>\n\n")
        out.write(f"#define DSP_HPF_HZ {args.hpf:.0f}\n#define DSP_HPF_ORDER {args.hpf_order if args.hpf > 0 else 0}\n")
        out.write(f"#define DSP_LPF_HZ {args.lpf:.0f}\n")
        out.write(f"#define DSP_LT_HZ {args.lt[2]:.0f} // Linkwitz target, 0 = none\n" if args.lt else
                  "#define DSP_LT_HZ 0 // Linkwitz target, 0 = none\n")
        out.write(f"#define DSP_BOX_ML {args.vb * 1000:.0f} // sealed box net volume, 0 = free air\n\n")
        out.write("/* BQ1..BQ3, TAS layout (b0 b1 b2 -a1 -a2, 5.27, MSB first) */\n")
        out.write("static const uint8_t dsp_fixed_bq[3][20] PROGMEM = {\n")
        for bq in fixed:
            out.write("  { " + ", ".join(f"0x{v:02X}" for v in tas_bytes(bq)) + " },\n")
        out.write("};\n\n")
        out.write(f"#define LOUDNESS_ENABLED {1 if enabled else 0}\n")
        out.write(f"#define LOUDNESS_SHELF_HZ {args.shelf:.0f}\n")
        out.write(f"#define LOUDNESS_MIN_X2 {lo_x2} // {lo_x2 / 2:+.1f} dB\n")
        out.write(f"#define LOUDNESS_MAX_X2 {hi_x2} // {hi_x2 / 2:+.1f} dB\n")
        out.write(f"#define LOUDNESS_TABLE_LEN {len(table)}\n")
        out.write(f"#define DSP_VOLUME_LOUDEST 0x{loudest_ok:02X} // louder: cone over the limit even with the most bass cut\n\n")
        out.write(f"/* Bass shelf gain (0.5 dB steps, signed) at DIG_VOL raw 0x{VOLUME_0DB:02X} + index: cone under\n"
                  f" * {args.xmax_frac * 100:.0f}% of Xmax for a full scale sine at any frequency. Quieter: last entry. */\n")
        out.write("static const int8_t loudness_gain_x2[LOUDNESS_TABLE_LEN] PROGMEM = {\n  ")
        out.write(", ".join(str(v) for v in table))
        out.write("\n};\n\n")
        out.write(f"/* Low shelf {args.shelf:.0f} Hz for gain steps LOUDNESS_MIN_X2..LOUDNESS_MAX_X2 */\n")
        out.write(f"static const uint8_t loudness_bq[{len(shelves)}][20] PROGMEM = {{\n")
        for i, bq in enumerate(shelves):
            out.write("  { " + ", ".join(f"0x{v:02X}" for v in tas_bytes(bq)) + f" }}, // {(lo_x2 + i) / 2:+.1f} dB\n")
        out.write("};\n\n#endif\n")

    # what the bench must find in the chip
    with open(args.out + ".expect", "w") as out:
        for f in (20, 35, 50, 70, 100, 150, 300, 1000, 5000, 10000, 15000):
            out.write(f"fixed {f} {20 * math.log10(response(fixed, f, fs)):.3f}\n")
        for i, g in enumerate(table):
            out.write(f"shelf_x2 {VOLUME_0DB + i} {g}\n")
        out.write(f"shelf_hz {args.shelf}\n")

    # summary
    where = f"sealed {args.vb:.3f} L" if args.vb > 0 else "free air"
    msg = f"dsp: {where}, fixed EQ"
    if args.hpf:
        msg += f" HP {args.hpf:.0f} Hz/{args.hpf_order}"
    if args.lt:
        msg += f" LT {args.lt[0]:.0f}->{args.lt[2]:.0f} Hz"
    if args.lpf:
        msg += f" LP {args.lpf:.0f} Hz"
    if enabled:
        def f3(extra):
            chain = fixed + extra
            ref = drv.acceleration(1000) * response(chain, 1000, fs)
            low = [f for f in freqs if f < 1000]
            return next(f for f in reversed(low) if drv.acceleration(f) * response(chain, f, fs) / ref < 10 ** (-3 / 20))
        steps = ", ".join(f"{-i / 2:+.0f}dB vol: {g / 2:+.1f}dB bass" for i, g in enumerate(table) if i % 4 == 0)
        msg += f"; bass shelf {args.shelf:.0f} Hz: {steps}, quieter: {table[-1] / 2:+.1f}dB"
        if args.vb > 0:  # free air: the model has no front/back cancellation, an F3 would be meaningless
            msg += (f"; F3 {f3([]):.0f} Hz (shelf 0), "
                    f"{f3([low_shelf(args.shelf, table[0] / 2, fs)]):.0f} Hz at max volume")
        if loudest_ok > VOLUME_0DB:
            msg += f"; VOLUME CAPPED at -{(loudest_ok - VOLUME_0DB) / 2:.1f} dB"
    print(msg)


if __name__ == "__main__":
    main()

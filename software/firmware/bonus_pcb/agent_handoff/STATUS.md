# Status / handoff — bonus_pcb TAS5805M firmware (2026-10-04)

Supersedes the "current state" parts of `BRIEF.md` (kept as the original brief). User-facing
docs: `../README.md`. Session report (French): `REPORT_2026-10-04.md`.

Tags: **[HW]** observed on the real board, **[SIM]** simavr bench / Python model only,
**[DS]** read in the TI datasheet, **[CALC]** computed, not measured.

## 1. What works end to end [HW]
PC file -> `tools/stream.py` (ffmpeg, Calf Bass Enhancer, limiter, mu-law) -> USART0 500 kbaud
-> board RX buffer -> I2S (USART1 SPI master + Timer1 LRCLK) -> TAS5805M PBTL -> Dayton ND91-4,
PVDD 10 V, free air. Music plays, volume keys work, loudness follows the volume, no underruns.

## 2. Hardware facts
- Pins from the KiCad schematic, all confirmed by working hardware: SDIN PD3/TXD1, SCLK PD4/XCK1,
  LRCLK PD5/OC1A, PDN PC2, ADR/FAULT PC3, I2C PC0/PC1, console PD0/PD1. TXS0108E between 5 V and 3.3 V. [HW]
- TAS address 0x2C although R6 = 15 k (datasheet table says 0x2D); firmware probes both. [HW]
- TAS NACKs everything without PVDD, even with DVDD present (board LDO). [HW]
- PBTL output wiring matches TI figure 8-9. [DS + schematic]
- C23/C24 are labelled "18uF" on 0603 in the schematic, surely 18 pF: fix the BOM. Crystal value is blank
  in the schematic; 16 MHz confirmed by UART timing. [schematic]
- Adapter is a CP2102 on /dev/ttyUSB5. It garbles 1 Mbaud (Linux driver rounds the rate), 500 kbaud
  is clean. Opening the port resets the board (DTR). [HW]
- Flashing sometimes fails with urclock sync errors, then works on retry: suspected flaky J1 wiring
  (a TX bad contact was found earlier). [HW]

## 3. Key decisions and why
- **LRCLK from Timer1 OC1A, not toggled in the ISR**: ISR latency would put the edge >1 bit late.
  Hardware LRCLK is jitter-free; its phase vs SCLK is calibrated at boot by a software logic analyser
  (`i2s_probe.c`, PIND sampled every 3 cycles). Result: 0 cycle error, first try. [HW]
- **fs 41 667 Hz (UBRR 5)**: only rate the TAS auto-detection accepts with a 16 MHz crystal (48k class).
  UBRR 6 rejected in auto, works with FS_MODE=6 (forced 32k, FS error ignored); 1 kHz tone measured
  999.79 Hz both ways. [HW]
- **mu-law 8 bit at 500 kbaud** instead of s16 at 1 Mbaud: CP2102 limit. s16 path kept, sim-only. [HW/SIM]
- **Credit flow control** (board reports free space + total received): immune to lost messages. [HW]
- **Volume over the stream** with escape 0x7F (mu-law "-0"); applied when played (~0.2 s latency). [HW]
- **Speaker protection inside the TAS**: AGAIN + loudest DIG_VOL from `min(PVDD, sqrt(W*R))`;
  DSP biquads (book 0xAA page 0x24, Q5.27, b0 b1 b2 -a1 -a2) for HPF/LPF/loudness. Coefficient
  layout from the sonocotta PPC3 exports; filters proven on HW (HPF at 1200 Hz killed the low sweep
  steps). [HW]
- **ND91-4 HPF 60 Hz 2nd order**: from Dayton T/S (Re 4.3, Le 0.83 mH, Bl 4.59, Mms 4.8 g,
  Cms 0.96 mm/N, Qms 4.24, Xmax 4.6 mm): worst free-air excursion 3.57 mm = 78% Xmax at 9.88 Vpk. [CALC]
  The user found 150 Hz 4th order too aggressive.
- **Loudness**: BQ4 low shelf 150 Hz, gain per volume step from `tools/gen_loudness.py`
  (cone < 80% Xmax, full scale sine, any frequency, through the exact digital filters). Table and
  biquad bytes generated at build time. Louder = shelf down first, then volume. [CALC + SIM + HW by ear]
- **I2C 400 kHz** (`I2C_BDIV 12`): live biquad writes at 100 kHz (~4 ms) underran the 1.5 ms I2S ring.
  Ring is also refilled between I2C transactions (`produce_idle`). Works through the TXS0108E. [HW]
- **No runtime float during playback**: `powf`/`cosf` on the AVR took ~1 ms and caused an underrun;
  loudness coefficients are precomputed. HPF/LPF still computed with float, at init only. [HW]
- **Output faults latch off** (CHAN_FAULT OC/DC, OTSD): HiZ until reset, never auto-cleared.
  Clock/PVDD faults are cleared and retried. [SIM fault injection; not provoked on HW]
- **Virtual bass = Calf Bass Enhancer** (LV2, through ffmpeg, PC side). A home-made Chebyshev
  version saturated (peaks 1.8 FS, limiter pumping, envelope clipping) and was removed. ffmpeg's
  own `virtualbass` boosts the fundamental (useless in free air), not used. [measured on synthetic
  music; user's ear: "c'est bien mieux" with loudness]

## 4. Not possible / not done (and why)
- Harmonic generation inside the TAS: ROM process flow, no documented nonlinear block.
- TAS AGL (limiter): addresses known (book 0x8C page 0x2C) but the rate coefficient encoding is
  undocumented (values change between PPC3 exports); not used.
- `BQ_WR_CTRL1` (0x5C) glitch-free BQ update: semantics undocumented, not used; live writes are
  short and only on volume changes.
- Real deep bass in free air: physics (front/back cancellation). A baffle (40-60 cm board) or an
  in-wall mount is the next real improvement; the loudness table must then be regenerated.
- AVR-side DSP: ~120 cycles/sample left, not enough.

## 5. Open items / next steps
1. **Commit**: nothing committed since `e3131c8` (user's commit). Everything above is in the working tree.
2. SD card: user wants **no FAT**, raw sectors written by a custom PC program. Reuse the mu-law
   stream format so the same converted file works for both. SPI on PB4-PB7 via the 2nd TXS0108E,
   bare socket (3.3 V).
3. Interrupt-driven I2C (user's plan): removes the "I2C blocks the producer" constraint for good.
4. Baffle / enclosure for the ND91-4: then retune HPF, loudness (`gen_loudness.py` assumes free air).
5. Optional: 18.432 MHz crystal for exact 48 kHz; CH340 adapter for s16 at 1 Mbaud.
6. Schematic/BOM: C23/C24 value, crystal value.

## 6. Gotchas
- `make re flash` after changing any option: Make does not track `-D` flags.
- Two `make` in the same dir at once (e.g. sim + flash) can clash in `build/`.
- simavr 1.7 bugs worked around in `sim/tas_sim.c`: TWI TWINT is raise_sticky on megax4; UART counts
  11 bits/byte (always a parity bit), so the fake PC feeds slower than real.
- The status line needs the ring topped up before slow work: call `produce()` after anything that
  blocks (I2C, recovery) before formatting text.
- `tools/stream.py` needs `uv` (inline deps: pyserial), ffmpeg, and Calf for `--bass` > 0.

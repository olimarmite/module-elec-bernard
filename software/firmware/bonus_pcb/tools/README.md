# bonus_pcb tools

Scripts for the bonus board firmware (Python 3).

## `gen_eq.py`: speaker EQ generator

Computes the amp's speaker protection filters and writes
`includes/speaker_eq.h` (committed, so building needs no Python):

- 3 fixed biquads: high-pass 35 Hz, Linkwitz transform for the sealed box
  rev D (128 Hz → 70 Hz), low-pass 17 kHz;
- the bass shelf table: for each volume step, the largest 100 Hz shelf gain
  that keeps the cone under 80 % of Xmax, from the ND91-4's Thiele-Small
  model in the box; and the shelf biquads for every gain.

```sh
python3 tools/gen_eq.py > includes/speaker_eq.h
```

The table summary is printed on stderr. Run it again after changing the
speaker, the box, the analog gain (`SPEAKER_AGAIN` in `includes/speaker.h`)
or the I2S rate: the constants are at the top of the script.

## SD card

The SD card tool moved to the PC companion: `bernard sd`
(`software/pc_companion`).

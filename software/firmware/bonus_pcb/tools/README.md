# bonus_pcb tools

Scripts for the bonus board firmware. Python 3; run with
[uv](https://docs.astral.sh/uv/) when the script declares dependencies.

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

## `sdcard.py`: prepare the SD card

The board reads a **raw card** (no filesystem): a header, a directory, then
the tracks as WAV (16-bit mono, 41 667 Hz). This tool converts any audio
file, finds the tags (file tags, MusicBrainz, audio recognition), and
burns the card.

```sh
uv run tools/sdcard.py ~/Music                 # interactive: choose the card, the tracks, the order, burn
uv run tools/sdcard.py build --out card.img a.mp3 b.flac   # an image file only
uv run tools/sdcard.py inspect /dev/sdX        # print a card's directory
```

Needs `ffmpeg`. Burning **erases the card** (partition table, FAT). The
card layout is described at the top of the script; the firmware side is
`srcs/services/player/playlist.c`.

This tool will move into the PC companion (`bernard sd`, see
`software/pc_companion/ARCHITECTURE.md`).

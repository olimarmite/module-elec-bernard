# Status / handoff — bonus_pcb TAS5805M firmware (2026-10-04, updated 2026-10-18)

Supersedes the "current state" parts of `BRIEF.md` (kept as the original brief). User-facing
docs: `../README.md`. Session report (French): `REPORT_2026-10-04.md`.

Tags: **[HW]** observed on the real board, **[SIM]** simavr bench / Python model only,
**[DS]** read in the TI datasheet, **[CALC]** computed, not measured.

## 1. What works end to end [HW]
PC file -> `tools/stream.py` (ffmpeg, limiter, mu-law) -> USART0 500 kbaud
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
- **Loudness** (free air, superseded by 3b for the box): BQ4 low shelf 150 Hz, gain per volume step from the generator
  (cone < 80% Xmax, full scale sine, any frequency, through the exact digital filters). Table and
  biquad bytes generated at build time. Louder = shelf down first, then volume. [CALC + SIM + HW by ear]
- **I2C 400 kHz** (`I2C_BDIV 12`): live biquad writes at 100 kHz (~4 ms) underran the 1.5 ms I2S ring.
  Ring is also refilled between I2C transactions (`produce_idle`). Works through the TXS0108E. [HW]
- **No runtime float during playback**: `powf`/`cosf` on the AVR took ~1 ms and caused an underrun;
  loudness coefficients are precomputed. HPF/LPF still computed with float, at init only. [HW]
- **Output faults latch off** (CHAN_FAULT OC/DC, OTSD): HiZ until reset, never auto-cleared.
  Clock/PVDD faults are cleared and retried. [SIM fault injection; not provoked on HW]
- **Virtual bass: dropped (2026-10-14, user request).** Was Calf Bass Enhancer (LV2, through ffmpeg, PC side); its `nix build nixpkgs#calf` lookup hung stream.py. Before that: A home-made Chebyshev
  version saturated (peaks 1.8 FS, limiter pumping, envelope clipping) and was removed. ffmpeg's
  own `virtualbass` boosts the fundamental (useless in free air), not used. [measured on synthetic
  music; user's ear: "c'est bien mieux" with loudness]

## 3b. 2026-10-14: sealed enclosure rev D
- The ND91-4 is now in the sealed "stade" box rev D (`~/Documents/freecad/enceinte_enclosure/design/revD`,
  0.629 L net, fc 128 Hz, Qtc 0.71). PVDD 10 V. Makefile defaults: `SPEAKER=nd91 ENCLOSURE=revd PVDD=10`.
- `tools/gen_dsp.py` (replaces gen_loudness.py) computes ALL DSP coefficients at build time
  (`build/gen/dsp_gen.h` + `.expect`): BQ1 HP 35 Hz, BQ2 Linkwitz 128.1/0.709 -> 70/0.707,
  BQ3 LP 17 kHz, BQ4 volume-following 100 Hz shelf from -12 to +4 dB. The AVR has no float code left.
  My sealed model agrees with the enclosure design agent: box alone F3 126 Hz, with EQ 71 Hz (theirs 73). [CALC]
- With the LT, a full scale sine at 10 V would push the cone to 9 mm (195% Xmax): the shelf cuts
  -8.5 dB at max volume (F3 ~124 Hz there), 0 at -8 dB, +4 dB below -12 dB. [CALC + SIM]
- On the board: loads, Play, shelf follows the volume, no underruns. Sound quality by ear: pending. [HW]
- **DSP readback** (`tas5805m_verify_biquad`): at boot the 4 EQ biquads (80 bytes) are read back from
  the chip and compared with the generated bytes ("-> DSP verified"); after each volume change BQ4 is
  read back ("bass shelf readback ok"). Proven on HW at -20/0/-2/-8 dB; a 1-bit mutation in the fake
  TAS is detected (BQ2 MISMATCH). [HW + SIM]
- **produce() fills until the ring is really full** (re-checks free frames): with a single pass the ring
  was ~0.5 ms short when the next I2C transaction started, and set_volume + readback underran (measured
  with Timer2: 1.4 ms gaps vs 1.5 ms ring). Fixed, 0 underruns on HW. [HW]
- Supply current limit was 1 A: bass peaks with the Linkwitz boost can hit it (CC mode -> PVDD sag ->
  clipping, no fault reported). Set to 2 A. [user]
- Unknown: whether the box is stuffed (design README asks 5-8 g of polyester). Stuffed -> fc ~5% lower:
  LT_F0 about 122 Hz. Best: measure the impedance peak and set LT_F0 to it.
- Removed: Calf virtual bass in stream.py (its `nix build` lookup hung the script; user: "oublie calf").
- The 5 V "saturation" the user heard was the 10 V profile flashed while running at 5 V (full scale
  9.88 V on a 5 V rail). Always keep `PVDD` = the real supply.

## 3c. 2026-10-14 evening
- `tools/stream_live.py`: live PC audio (PipeWire/PulseAudio monitor via ffmpeg, optional virtual sink
  "Bernard_TAS5805M"), board buffer held at ~150 ms latency, drops oldest bytes only on real clock
  drift (0 in steady state on HW). Unknown --source is rejected (pulse would fall back to the mic). [HW]
- The board rebooted once mid-stream after the user moved the speaker (old firmware, cause unknown;
  suspect J1 contact). Firmware now prints the reset cause at boot (MCUSR + Urboot r2; Urboot starts the
  app with a watchdog reset, so WDRF alone = reset pin). BOD fuse = 2.7 V. [HW]
- `Board` (stream.py, used by both scripts) survives a board reboot (counter restart / banner) and a
  lost USB port (reopen loop), and resends the volume. Proven by resetting the board mid-stream. [HW]
- Asm vs C measured (avr-gcc 15 -Os): UDRE ISR 39 vs 57 cycles/byte, RX ISR 46 vs 54; C would cost
  +80 cycles per 384-cycle frame (53% -> 73% CPU in ISRs). Advice given: keep UDRE asm, RX could be C.
  Not changed (user to decide). Probe capture + TCNT1 shift must stay asm (cycle-exact timing).
- Next: SD card, raw custom format (no FS). Proposal sent to the user (header sector + track table,
  same mu-law as the stream, tools/sdcard.py with device safety, CMD18 into the same 8 KB buffer).
  Open questions: SD reader available? card type? playback control? who writes the SPI/SD driver?

## 3d. SD card (2026-10-14 night)
- Wiring (schematic): SD header pin 1 MOSI/PB5, 2 MISO/PB6, 3 SCK/PB7, 4 CS/PB4, 5 GND, 6 3.3V (U11), via
  the 2nd TXS0108E. User wired a bare socket to it.
- `srcs/sd/` read-only SPI driver (CMD0/8/ACMD41/58, CSD, CID, CMD17), probe printed at boot. [HW]
  The card: SDHC 14950 MB, CID MID 0xC9 "MSSD0"; sector 0 had an MBR (55 AA).
- User wants plain WAV on the card, no filesystem. `tools/sdcard.py`: curses TUI (pick, order, convert
  WAV PCM s16 mono 41667 + EBU R128 -16 LUFS, sanitize names, burn with typed confirmation + sudo dd +
  readback compare) + build/inspect/devices CLI. Layout: LBA 0 header "BRNRDSD1", LBA 1-63 directory
  (64 B entries: LBA, WAV size, data offset, data size, ms, name), WAVs from LBA 64 sector aligned.
  Keeps the tracks already on the card: incremental burn (new WAVs after the old data end, directory
  written last), reorder/remove = directory only, optional compact (read back kept tracks, full rewrite).
  Tested on a 64 MB fake card file (raw access mocked): incremental, remove+compact, blank card -> all OK.
  Tested: image build + inspect, TUI driven through a pty (old flow). The burn itself was NOT run
  by me (user's sudo + typed confirmation). The card is /dev/sda (USB reader) on the user's PC.
- Directory now VERSION 2 (128 B entries: numbers, title 40, artist 36, album 32; 252 tracks max);
  firmware still reads version 1. Metadata: tags > "Artist - Title" file name; TUI e (edit), l/L
  MusicBrainz text search (strict: title sim >= 0.85 + artist sim >= 0.7, or length +-3 s when no
  artist; official studio album preferred; existing tags kept; q_title/q_artist keep the original
  script for the query), f/F recognition: AcoustID first (user's key stored in ~/.config/bonus_sdcard/acoustid_key,
  NOT in the repo; fingerprint computed by ffmpeg's chromaprint muxer (Fedora ffmpeg has it), fpcalc only as fallback), then Shazam via
  shazamio (+ audioop-lts on py3.13): 2 of up to 3 passages must agree, never overrides contradicting
  tags (Shazam gave a wrong song for '2-22 Temperance', AcoustID got it right; AcoustID misses 'horse'). Everything ASCII via unidecode (script runs with `uv run`, PEP 723). LIST/INFO chunk appended
  after the samples (44-byte header unchanged for the firmware).
- Firmware SD playback (2026-10-14 night): srcs/player/ (directory + CRC-32, per-track RIFF check,
  CMD18 a 64-byte chunk per main-loop turn straight into a 2 KB ring, CMD12 sent raw with stuff byte,
  sd_set_idle(produce_idle) during blocking SD ops). Source = SD if a playlist, else PC; a PC stream
  takes over (>= 32 RX bytes pending), back to SD after 3 s without PC bytes; console keys n/p/space/
  +/-/m/h (debounce 400 I2S frames). WAV rate field = fs rounded (41667; I2S_SAMPLE_RATE is 41666).
  All console literals moved to flash (uart_print_P/uart_queue_P + PSTR): RAM 91% -> 76%.
- Bench: make sim-sd (fake SDHC on simavr SPI, CS PB4) all OK; make sim-sd-image SD_IMAGE=... runs the
  firmware on a sdcard.py image (OK with a 3-track tagged image). Other benches still pass.
- HW (2026-10-14 late): user burned the card (6 tagged tracks), SD playback works: buf ~1960/2047,
  starved=00, underruns=00, real-time position. First version starved (buf=0 starved=FF, 0.6x real
  time): boot benchmark showed the card is fine (209 kB/s, no wait between blocks), the CPU was the
  limit (per-sample next_sample()/player_next() ~100 cycles + spi_xfer() call per byte). Fixed with
  i2s_write_mono_le() bulk copy (~20 cycles/frame) and an overlapped SPI loop in sd_stream_read
  (SPDR written before storing the previous byte): benchmark 448 kB/s with the ISR running.
- Budget per I2S frame (384 cycles @ fs 41666): UDRE ISR ~156 (40%), SD ~2 B x ~21 cycles + chunk
  overhead (~18% wall at 83 kB/s), producer ~20 + loop. Free CPU not measured (estimated ~30%).
- Mono idea from the user (send only the left slot): the TAS needs 32 BCK/frame and MSPIM only clocks
  while sending, UDR1 + shift register = one byte per UDRE: still 4 ISR/frame; a constant right slot
  would save ~5% at most. Not done (advised against for now).
- Makefile flags (VOLUME etc.) are not dependency-tracked: make re after changing them.

## 3e. Main board link, flashing through the main, SD as a CD (2026-10-18) [HW]
Default build is now `SOURCE=main`: the bonus plays the SD card and is a media source of the
main board over J1 <-> J10 (main USART1, PD4 on our RESET via R31 470R). README "Carte branchée
sur la main" has the protocol and the procedures. Validated on the boards (ND91-4, PVDD 10 V).
- **Link** (`srcs/link/link.c`, ~150 lines): 250000 8N1, main_pcb media API: `'m'` + 133-byte
  update out (track start after the WAV header check, pause, card gone, every second), ACK window
  2, an update stalled for 1 s is dropped (no resend logic: the next one carries the full state).
  In: STX p/n/b/v ETX. No text console in this build (`UART_CONSOLE=0`).
- **Main side** (`main_pcb`): `api_uart_t` per UART (`apiPc`, `apiBonus`, still polled, all
  waiting bytes read per tick but none once a command is complete), logs on the PC only,
  `media.c` one source plays at a time (start of playback takes over, the other gets a pause).
- **Flash through the main**: API `'f'` = bridge USART0 <-> USART1 (`bonus_flash.c`),
  `tools/flash_via_main.py` / `make flash-main`. Pitfalls found on the hardware, all handled:
  pyserial 3.5 cannot open 250000 on Linux (termios2/BOTHER, like media_api.py); avrdude toggles
  DTR when it opens a port even with `-x noautoreset` -> it runs on a pty the script forwards;
  Urboot (autobaud, 1 s window) eats the first GET_SYNC to measure the rate and avrdude only
  sends 0x30 once -> the main pre-syncs with `0x30 0x20` right after the reset, and the reset
  happens on avrdude's first sync so its start-up does not eat the window; the forwarder must
  not wait for a full read (50 ms per reply broke avrdude's reads).
- **SD as a CD**: card pulled while playing -> no block token for ~150 ms -> error, one CSD read
  confirms the card is gone (no 6 x 100 ms tries) -> "no SD card" sent at once; paused -> the
  CMD18 read is closed (CMD12) and the card polled every second (CSD); resume re-opens CMD18 at
  the right sector and drops the bytes already read (`sim-sd-pause` checks sample exactness).
  Retried every second, a card put back plays from track 1. End to end ~1 s (main loop speed).
- **The hang on card removal** (screen frozen, no update ever again) took a debug session:
  `produce()` looped "until the I2S ring is full". With the SD ring empty, a silence frame through
  `next_sample()` costs more than the ISR needs to send one (40% CPU is the I2S ISR): the ring
  never filled, the loop never ended, and `player_service()` (where the removal is detected)
  never ran again. Fix: 2 passes max. Also: the SD benchmark had no timeout (now console builds
  only), SPIF waits are bounded (`sd_spi_timeouts`), ACMD41 loop really ~1 s, and a 2 s watchdog
  restarts the board if the main loop ever stops. Found with a breadcrumb in `.noinit` RAM
  printed after the watchdog reset, through `tools/console_via_main.py` (console build at 250000).
- A badly seated card reads exactly like no card (`no answer to CMD0`, R1 0xFF).
- Known limits: the main loop is slow (screen redraws, 1 byte per tick before), so an update
  takes up to ~0.5-1 s to reach the screen; the console is not available in the link build.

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
0. **Planned: a clean re-implementation with the user**, based on what 3e taught (link, bridge,
   CD behaviour, the produce() hang). Keep it KISS and readable, main_pcb side first.
1. ~~Commit~~ 3e is committed on `olimarmite/bonus-flash-via-main`.
2. SD card: user wants **no FAT**, raw sectors written by a custom PC program. Reuse the mu-law
   stream format so the same converted file works for both. SPI on PB4-PB7 via the 2nd TXS0108E,
   bare socket (3.3 V).
3. Interrupt-driven I2C (user's plan): removes the "I2C blocks the producer" constraint for good.
4. ~~Enclosure~~ done (rev D, see 3b). Next: confirm stuffing / measure the impedance peak, retune LT_F0.
5. Optional: 18.432 MHz crystal for exact 48 kHz; CH340 adapter for s16 at 1 Mbaud.
6. Schematic/BOM: C23/C24 value, crystal value.

## 6. Gotchas
- `make re flash` after changing any option: Make does not track `-D` flags.
- Two `make` in the same dir at once (e.g. sim + flash) can clash in `build/`.
- simavr 1.7 bugs worked around in `sim/tas_sim.c`: TWI TWINT is raise_sticky on megax4; UART counts
  11 bits/byte (always a parity bit), so the fake PC feeds slower than real.
- The status line needs the ring topped up before slow work: call `produce()` after anything that
  blocks (I2C, recovery) before formatting text.
- `tools/stream.py` needs `uv` (inline deps: pyserial) and ffmpeg. Its default `--port` is /dev/ttyUSB5, the CP2102 is now on /dev/ttyUSB0.

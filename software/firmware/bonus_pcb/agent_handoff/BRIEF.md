# Agent brief: bare-metal TAS5805M audio amp on ATmega1284P

> **2026-10-04: this is the original brief, kept for history. Current state, verified facts and
> next steps are in `STATUS.md`; usage in `../README.md`.** Several items below are now resolved
> (pins, SAP_CTRL1 encoding, sample rate, ISR design).

Handoff document. It is written so an agent with **no access to the previous
conversation** can continue the work. Everything marked **[VERIFIED-HW]** was
observed on the user's real board. **[VERIFIED-DS]** = read in TI's datasheet.
**[ASSUMED]** / **[UNKNOWN]** = not confirmed; confirm before relying on it.
When in doubt, ask the user (see section 10) instead of guessing.

---

## 0. TL;DR

- Goal: play audio (eventually music from an SD card) through a TI **TAS5805M**
  Class-D amplifier driven by a **bare ATmega1284P**, in **bare-metal C**
  (avr-gcc/avr-libc, no Arduino core). Mono (amp is wired **PBTL**).
- Audio transport: **I2S generated with USART in Master-SPI (MSPIM) mode**
  (hardware BCLK + SDATA, software word-select GPIO, byte-fed from the UDRE ISR).
  No MCLK is needed by the TAS5805M (internal PLL locks to BCLK).
- Control: I2C (TWI). **The user's own I2C driver is written and proven on real
  hardware in both directions** (bus scan finds the amp at **0x2C**; write +
  read-back round-trip on a register matched).
- **No speaker/driver is connected right now.** Verification must be done through
  fault/status registers, UART logs and (if the user has one) a scope/logic analyzer.
- The user is learning and writes core drivers themselves. They now want an agent
  to do the build-out. **Match their style (section 1), don't redesign their I2C API.**
- **Critical new finding (section 8.2):** the TAS5805M only supports sample rates
  **32-96 kHz**. The 16 kHz "bring-up" rate used in the earlier reference code is
  **out of spec**. At 16 MHz the practical choice is **35.714 kHz (UBRR=6)**, which
  leaves only **112 CPU cycles per byte**; the earlier reference ISR (about 100+
  cycles) will not fit and must be redesigned.

---

## 1. Working agreement and code style

- Language: C (gnu11), `avr-gcc` 7.x era toolchain, `-Os`, `-Wall -Wextra`.
- Style used by the user: snake_case, 2-space indent, small functions, short inline
  comments in English, one module per directory under `srcs/<module>/` with public
  headers in `includes/`.
- **Error convention (do not change):** every I2C function returns `i2c_error_t`;
  any value produced comes back through an out-parameter (`uint8_t *data`). Never
  return data and error in the same integer (an earlier version did, and an
  `if (i2c_read_ack() != I2C_ERROR_OK)` check silently misinterpreted real data as
  an error while compiling with zero warnings).
- Keep modules small and separate concerns. Keep `main.c` thin (orchestration).
- Tell the user honestly what you verified and how. Distinguish "compiles",
  "simulated", "measured on hardware". Never claim hardware verification you did
  not get from the user.
- The user speaks French and English. Reply in the language they write in.
- Do **not** commit/push or touch hardware assumptions without being asked.

---

## 2. Hardware facts

| Item | Value | Status |
|---|---|---|
| MCU | ATmega1284P on a bare board (MightyCore pinout), 5 V logic | VERIFIED-HW |
| Clock | 16 MHz external crystal (UART text at 115200 came out clean, which would not happen with a materially different clock) | VERIFIED-HW (indirect) |
| Amp | TAS5805M breakout. **I2C 7-bit address 0x2C** (not 0x2D) | VERIFIED-HW |
| Amp power | PVDD = **5 V shared with the MCU rail**. Datasheet PVDD range 4.5-26.4 V | VERIFIED-DS + HW |
| DVDD | Separate on the bare chip (1.62-3.63 V) but generated on the breakout from PVDD (the chip answered I2C with only PVDD+GND wired) | VERIFIED-HW |
| I2C pins | PC0 = SCL, PC1 = SDA (hardware TWI, fixed). Pull-ups present | VERIFIED-HW |
| PDN pin | wired to **PC2** (note: PC2 is also JTAG TCK; JTAG is already fuse-disabled; `MCUCR \|= JTD` twice is a harmless defensive no-op) | VERIFIED-HW |
| Output stage | **PBTL** (both H-bridges paralleled, mono). Chip reads only the **left** I2S slot in PBTL | stated by user; wiring diagram vs TI's PBTL diagram not independently verified |
| Speaker | **none connected** | stated by user |
| FAULT pin | whether the amp's FAULT/ADR line is routed to an MCU pin | **UNKNOWN** |
| I2S wiring (BCLK / WS / SDIN to MCU pins) | **UNKNOWN** - the previous design assumed BCLK=PB0 (XCK0), SDATA=PD1 (TXD0), WS=PB1; the user has not confirmed their wiring | **UNKNOWN - ask** |
| Programming/serial adapter | Silicon Labs CP210x USB-UART on `/dev/ttyUSB0`, almost certainly on USART0 (PD0/PD1) | VERIFIED-HW (adapter), USART0 ASSUMED |

Safety (the only real damage risks are electrical, not register-related):
registers are volatile and PDN power-cycle always restores defaults, so wrong
I2C writes cannot brick the chip. Real risks: PVDD overvoltage/reverse polarity,
shorted outputs, speaker below the minimum PBTL impedance, overheating, hot-plugging
a speaker. Before the first speaker: confirm OUT_A/OUT_B PBTL wiring against TI's
PBTL diagram and the PBTL minimum load impedance (datasheet), start at low volume.

---

## 3. Toolchain, build, flash

- Board package: **MightyCore** (Arduino IDE 2 installed it at
  `~/.arduino15/packages/MightyCore/...`). Bootloader is **Urboot**, **not Optiboot**.
- Therefore avrdude needs programmer **`-c urclock`** (not `arduino`, not `wiring` -
  both were tried and failed with sync errors) **and `-x nometadata`**,
  `-b 115200`, `-P /dev/ttyUSB0`, `-D`, part `-p atmega1284p`.
- The ground-truth command Arduino IDE ran (obtained via "show verbose output during
  upload"):
  `avrdude -C<MightyCore avrdude.conf> -v -V -patmega1284p -curclock -P/dev/ttyUSB0 -b115200 -D -xnometadata -Ueeprom:w:<x>.eep:i -Uflash:w:<x>.hex:i`
  using MightyCore's bundled avrdude **8.0-arduino.1**
  (`~/.arduino15/packages/MightyCore/tools/avrdude/8.0-arduino.1/bin/avrdude` and
  `.../etc/avrdude.conf`). The system avrdude may be too old to know `urclock`; if it
  says "invalid programmer id", point the Makefile at the bundled binary + conf.
- The user's Makefile (reconstruction in Appendix D, repo copy is authoritative):
  explicit `SRCS` list (new .c files must be added), `-I includes/`,
  `-D F_CPU=16000000UL`, `-mmcu=atmega1284p`, objects under `build/objs/`, linked
  artifact `build/artifacts/main.bin` (it is actually an ELF), then
  `avr-objcopy -O ihex`. `make flash` runs avrdude.
- Recommended Makefile hardening: enable `-Wall -Wextra` (they were commented out),
  add `-Wstrict-prototypes -Wmissing-prototypes`, add `-include $(OBJS:.o=.d)` (the
  `.d` files are generated by `-MMD` but never read, so header edits do not rebuild).
- avr-gcc here does **not** default to `-fshort-enums`: an `enum` is **2 bytes**
  unless you pass `-fshort-enums`. Don't rely on 1-byte enums.
- `util/setbaud.h` at 16 MHz / 115200 gives 2.12 % baud error (U2X), just above its
  default 2 % tolerance and emits `#warning "Baud rate achieved is higher than allowed"`.
  The UART text is readable in practice; to silence it: `#define BAUD_TOL 3` before
  the include.
- No `simavr` support for MSPIM (see 8.6), so audio waveform checks need either a
  Python model or real instruments.

---

## 4. Repository layout

Today (user's repo, approximately):

```
Makefile
includes/   i2c.h  uart.h
srcs/
  main.c            <- has grown into a pile of test functions (needs cleanup)
  i2c/i2c.c         <- USER'S driver, proven on hardware
  uart/uart.c       <- TX-only debug console, USART0, uses <util/setbaud.h>
```

Suggested target (matches their `srcs/<module>/` habit):

```
includes/  i2c.h  uart.h  tas5805m.h  tas5805m_regs.h  i2s.h  board.h
srcs/
  main.c              thin: board_init, uart_init, i2c_init, i2s_start, tas5805m_init, loop
  board/board.c       JTAG disable, pin setup that is not amp-specific
  i2c/i2c.c
  uart/uart.c
  tas5805m/tas5805m.c register helpers, init sequence, volume/mute/faults, PDN pulse
  i2s/i2s.c           USART MSPIM + lean ISR + ring buffer + sample producer API
```

Everything TAS5805M-specific (register constants, `tas_write_reg`/`tas_read_reg`, PDN)
currently lives inside `main.c` and must move into `srcs/tas5805m/`.

---

## 5. Hard-won lessons (do not relearn these)

1. **Zero compiler warnings is not correctness.** The nastiest bugs here compiled clean
   (data-vs-status mix-up, missing repeated START, missing address shift).
2. **SLA+R/W byte** = `(addr7 << 1) | R/W`. `i2c_write_address()` / `i2c_read_adress()`
   take the plain 7-bit address and do the shift themselves.
3. **Repeated START** is mandatory between the register-pointer write and the read.
   Read sequence: `START, SLA+W, reg, (repeated) START, SLA+R, [ACK bytes...], NACK last byte, STOP`.
   Do **not** send SLA+W again after the repeated START (a test harness did, and the
   result was a correctly-detected `I2C_ERROR_READ_ADDRESS_FAILED`).
4. ACK/NACK is the master telling the slave whether to keep sending: ACK all but the
   last byte, NACK the last.
5. TWI status codes (`util/twi.h`): `TW_START 0x08`, `TW_REP_START 0x10`,
   `TW_MT_SLA_ACK 0x18`, `TW_MT_SLA_NACK 0x20`, `TW_MT_DATA_ACK 0x28`,
   `TW_MT_DATA_NACK 0x30`, `TW_MR_SLA_ACK 0x40`, `TW_MR_SLA_NACK 0x48`,
   `TW_MR_DATA_ACK 0x50`, `TW_MR_DATA_NACK 0x58`, arbitration lost `0x38`.
   `TWSR` low bits are the prescaler, so mask: `TWSR & 0xF8`. `i2c_init` forces
   prescaler 1 (`TWSR = 0`).
6. **Never wrap I2C in `cli()/sei()`.** An I2C transaction can take >100 us; globally
   disabling interrupts would starve the audio ISR and glitch the sound. The user's
   driver is interrupt-safe; keep it that way. (They plan a fully interrupt-driven/async
   I2C later - "no loop hanging". Keep status and data separate so that transition is easy.)
7. **I2C timeout sizing:** the `i2c_wait()` loop is ~10 cycles/iteration (measured from
   the generated assembly) = 0.625 us @ 16 MHz. A normal single-byte transfer at 100 kHz
   is ~90 us. The current `I2C_TIMEOUT 100` (uint8_t) = **62.5 us < 90 us**, so it can
   time out on a healthy bus. See fix list in section 6.
8. Bit-clock for TWI at 100 kHz, 16 MHz, prescaler 1: `TWBR = ((F_CPU/SCL) - 16)/2 = 72`.
9. `PC2` doubles as JTAG TCK; PDN must be pulsed LOW ~20 ms then HIGH, then wait ~100 ms
   before the first I2C access. The chip NAKs everything while PDN is low **or while
   PVDD is unpowered** (the original "0 devices found" turned out to be PVDD missing).
10. `RXD0` in MSPIM mode is the MISO-equivalent **input**; it cannot be used as a second
    transmit line. True stereo needs no second wire: it is just different data in the
    left and right time slots of the same SDATA line.
11. The reference code's `tas5805m_regs.h` says `SAP_CTRL1 = 0x33`; **0x33 is the register
    address**. The value written by the init sequence is `FMT_LJ | WLEN_16 = 0x30`
    (encoding unverified, see 7.5).

---

## 6. The I2C driver (current state) and what to fix

Appendix A has the current `i2c.h` / `i2c.c` verbatim (reconstructed from the user's last
posted version; the repo is authoritative). It is functionally proven. Fix list, in
priority order (user was told about all of these):

1. `I2C_TIMEOUT` is too small. Use a `uint16_t` counter and a few thousand iterations
   (e.g. 4000 ~ 2.5 ms @ 16 MHz), or time it explicitly. It only matters on a dead bus,
   so generous is free.
2. `i2c_wait()` returns `I2C_ERROR_TIMEOUT` when the counter reaches 0 even if `TWINT` was
   set on the very last iteration. Prefer checking `TWINT` after the loop.
3. Rename `i2c_read_adress` -> `i2c_read_address` (typo) now, before more callers exist.
4. `uint8_t i2c_status()`, `i2c_example()` and friends use empty parentheses; use `(void)`.
5. Header: put the error enum + prototypes in `includes/i2c.h` and include it from `i2c.c`
   (the user had `// #include "i2c.h"` commented out).
6. Optionally one more error code for "device NAKed a data byte" vs "address", but keep the
   existing codes stable (`I2C_ERROR_OK=0`, `START_FAILED=1`, `WRITE_ADDRESS_FAILED=2`,
   `WRITE_DATA_FAILED=3`, `READ_ADDRESS_FAILED=4`, `TIMEOUT=5`).
7. Keep `i2c_stop()` calls on every failure path (the bus stays owned otherwise).

Provide thin register helpers on top (in `tas5805m.c`, not `i2c.c`):
`tas5805m_write_reg(reg, val)` and `tas5805m_read_reg(reg, &val)` using exactly the
proven sequences (both are in the current `main.c`; Appendix B).

---

## 7. TAS5805M control

### 7.1 Addressing and book/page
I2C address **0x2C** [VERIFIED-HW]. The register file is banked: `0x7F` = BOOK select,
`0x00` = PAGE select (both reachable from any bank). Normal control registers live in
Book 0 / Page 0. The init sequence temporarily visits Page 1.

### 7.2 Register map (Book 0 / Page 0)
Addresses come from the TI datasheet and the sonocotta/esp32-tas5805m-dac driver
(addresses cross-checked, bit encodings NOT all checked, see 7.5):

```
0x00 PAGE          0x7F BOOK
0x01 RESET_CTRL    (0x11 = reset registers + DSP core, self-clearing)
0x02 DEVICE_CTRL_1 (bit2: 0 = BTL, 1 = PBTL)           <- this board: PBTL
0x03 DEVICE_CTRL_2 (bits[1:0] state: 00 DeepSleep 01 Sleep 10 HiZ 11 Play; bit3 = soft mute)
0x30 SDOUT_SEL     0x31 I2S_CTRL    0x33 SAP_CTRL1 (format / word length)
0x34 SAP_CTRL2     0x35 SAP_CTRL3
0x37 FS_MON        0x38 BCK_MON     0x39 CLKDET_STATUS   (live clock diagnostics)
0x4C DIG_VOL_CTRL  (0x00 = +24 dB ... 0x30 = 0 dB ... 0xFF = mute; LOWER = LOUDER)
0x50 AUTO_MUTE_CTRL 0x51 AUTO_MUTE_TIME 0x53 ANA_CTRL 0x54 AGAIN
0x60 ADR_PIN_CTRL  0x61 ADR_PIN_CONFIG   (repurposes the ADR pin as a FAULT output after boot)
0x67 DIE_ID        0x68 POWER_STATE      0x69 AUTOMUTE_STATE
0x70 CHAN_FAULT    0x71 GLOBAL_FAULT1    0x72 GLOBAL_FAULT2   0x73 OT_WARNING
0x78 FAULT_CLEAR   (0x80 = clear analog faults)
```

Hardware-observed: writing `0xAB` to `0x4C` and reading it back returned `0xAB`.
Not yet exercised on the board: `DEVICE_CTRL_2` transitions, `RESET_CTRL` self-clear,
`DIE_ID` (value unknown), fault registers.

### 7.3 Power-up and state machine
1. PDN low >= ~20 ms, PDN high, wait ~100 ms (settling).
2. **Have a stable, valid BCLK/WS running before asking for Play** (the chip locks its
   internal PLL to BCLK). Without clocks, Play will raise a clock fault; that is a good
   *expected* result when testing without I2S, not a bug.
3. Run the init sequence (7.4), end in Play, then read the fault registers plus
   FS_MON / BCK_MON and print them.

### 7.4 Init sequence (adapted from sonocotta's "minimal" table, address changed to 0x2C, PBTL)
The reference code expresses it as `{reg, value}` pairs with `0xFF` as a "delay N ms"
sentinel. Appendix B has the verbatim table. Notes:
- `0x46=0x01`, `0x7D=0x11`, `0x7E=0xFF` and page-1 `0x51=0x05` are "factory recommended"
  values exported from TI PurePath Console 3; they have **no public bit-level meaning** -
  keep them verbatim, do not "clean them up".
- `ADR_PIN_CONFIG=0x0B`, `ADR_PIN_CTRL=0x01` switch the ADR pin into a fault output after
  the I2C address has been latched. Fine for the ESP32 reference board; confirm it does not
  fight the resistor that sets this board's address (0x2C) if a FAULT line is wired.
- `DEVICE_CTRL_1` = PBTL bit (`1<<2`) for this board.
- Volume: start conservatively (e.g. well below 0 dB) once a real speaker exists; the
  init sequence sets 0 dB (`0x30`).
- Excursion protection (later): primarily a high-pass biquad tuned to the speaker's
  Fs/Xmax; TI PurePath Console exports these as register arrays, but PPC3 access is
  gated by TI (company affiliation usually required). Not needed for bring-up.

### 7.5 Unverified register details (resolve against the datasheet register map)
The agent's datasheet fetches got truncated before the bit-level register map
(Section 7.6 / 8). Still open:
- **`SAP_CTRL1` (0x33) bit encoding.** Code writes `0x30` assuming [5:4] format
  (0=I2S, 1=TDM, 2=RJ, 3=LJ) and [1:0] word length (0=16-bit). Standard in the TI TAS58xx
  family, not confirmed for this chip. If audio ends up distorted rather than silent,
  check this first.
- `DEVICE_CTRL_2` state encoding is from the sonocotta driver (consistent with the
  datasheet snippet "Register 0x03 D[1:0]" selecting Shutdown/Deep Sleep/Sleep/HiZ/Play).
- ADR-pin-resistor-to-address table (Table 7-5) was not seen. 0x2C was found empirically.
- Download the PDF (https://www.ti.com/lit/ds/symlink/tas5805m.pdf) with a tool that can
  read it fully, or ask the user to attach it.

### 7.6 Fault handling plan (user's stated intent)
I2C traffic during playback should be rare (volume changes). So **do not poll the fault
registers continuously**. If the FAULT line is wired, watch that GPIO (active low, plain
input) and read `CHAN_FAULT/GLOBAL_FAULT1/GLOBAL_FAULT2/OT_WARNING` over I2C only when it
asserts, then `FAULT_CLEAR`.

---

## 8. I2S over USART (MSPIM)

### 8.1 Concept
USART in MSPIM (`UMSEL01:00 = 11`) behaves like a free-running SPI master: it generates
**BCLK on XCK** and shifts **SDATA out on TXD, MSB first**, one byte at a time. The UDRE
interrupt fires when the shift register has just taken the byte you queued, i.e. you must
queue the **next** byte. **WS/LRCLK is a plain GPIO** toggled in the ISR on byte boundaries.
No MCLK. USART0 pins: XCK0 = PB0, TXD0 = PD1. USART1 pins: XCK1 = PD4, TXD1 = PD3.

Format: **16-bit, 2-slot, left-justified** (MSB coincides with the WS edge). A frame is 4
bytes: `L_hi, L_lo, R_hi, R_lo`; WS goes high at the start of byte 0 and low at the start of
byte 2. LJ is chosen because WS only changes on byte boundaries.
Mono: put the same sample in both slots (in PBTL only the left slot is read anyway).
Mode bits: `UCPOL=0, UCPHA=0, UDORD=0` (data changes on falling BCLK, stable at the
rising edge, which is where an I2S/LJ receiver samples). This edge choice and the exact
chip-side format bits are **[UNVERIFIED]** (see 7.5).

True Philips I2S alternative (if the LJ encoding cannot be confirmed): WS leads the MSB by
one BCLK. With a byte-oriented shifter this is achievable by delaying the whole bit
stream one bit: slot word = `(lsb_of_previous_slot << 15) | (sample >> 1)`, computed when
filling the buffer (not in the ISR). Costs nothing in the ISR.

### 8.2 Sample-rate constraint (CRITICAL)
TAS5805M datasheet: **fS = 32 ... 96 kHz** (32, 44.1, 48, 88.2, 96) [VERIFIED-DS].
**16 kHz and 8 kHz are NOT supported.** I2S/LJ/RJ BCLK ratios 32 fS and 64 fS are valid,
so 16-bit stereo at 32 fS is fine. The chip measures LRCLK; the rate only has to land in
range (it need not be exactly 32.000 kHz), but pitch will be wrong if the source rate
differs.

MSPIM bit clock: `BCLK = F_CPU / (2*(UBRR+1))`; with 32 BCLK per frame
`fs = F_CPU / (64*(UBRR+1))` and **`cycles per byte = 16*(UBRR+1)`**.

At **16 MHz** (the user's crystal):

| UBRR | BCLK | fs | cycles/byte | in 32-96 kHz? |
|---|---|---|---|---|
| 2 | 2.667 MHz | 83.33 kHz | 48 | yes |
| 3 | 2.000 MHz | 62.50 kHz | 64 | yes |
| 4 | 1.600 MHz | 50.00 kHz | 80 | yes |
| 5 | 1.333 MHz | 41.67 kHz | 96 | yes |
| **6** | **1.143 MHz** | **35.714 kHz** | **112** | **yes (recommended default)** |
| 7 | 1.000 MHz | 31.25 kHz | 128 | no (2.3 % below 32 kHz) |

Exact standard rates are impossible at 16 MHz (32 kHz needs UBRR+1 = 7.81, 44.1 kHz
needs 5.67, 48 kHz needs 5.21). Hardware options (user decides, each needs a crystal
change): **18.432 MHz** gives *exact* 32 / 48 / 96 kHz (UBRR 8 / 5 / 2);
**20 MHz** (ATmega1284P max, ok at 5 V) gives 44.643 kHz with UBRR=6 (+1.2 % vs 44.1 kHz).
Note: cycles/byte = F_CPU/(4*fs) regardless of crystal, so a faster crystal buys cycles.

Playing 44.1/48 kHz content at 35.714 kHz will sound slow/low. For the first bring-up
(a generated tone) the exact rate does not matter; for SD playback either use a
matching crystal/rate or resample.

### 8.3 ISR cycle budget and why the old ISR must go
Measured from the generated assembly of the earlier reference ISR (Appendix C): avr-gcc
pushes **16 registers** (r0/r1, SREG, RAMPZ, r18-r27, r30-r31) because the ISR contains an
indirect call (`icall` to the sample callback), then pops 16. That is ~70-75 cycles of fixed
overhead per byte, before the switch/case body and the callback. With **112 cycles per
byte** it will not fit; 48-96 cycle budgets (higher fs) are hopeless in C with a callback.

Required ISR design:
- **No function-pointer call, no heavy C in the ISR.** A pre-filled **ring buffer** of
  already-expanded output bytes (`L_hi, L_lo, R_hi, R_lo, ...`), 256 bytes, page-aligned
  (`__attribute__((aligned(256)))`) so an 8-bit index wraps for free. The **main loop** fills it
  (sine table now, SD/WAV later). The ISR only: load next byte, write `UDR`, set/clear WS,
  advance index.
- Write it as a **naked / hand-written asm ISR** (or tightly constrained C) that saves only
  the 3-4 registers it uses. Target **<= ~40 cycles including entry/exit** so the main loop
  keeps >= ~60 % of the CPU.
- WS can be derived from the byte index with idempotent writes, no extra state:
  bit1 of the index clear -> `sbi PORTx, WS`; set -> `cbi PORTx, WS` (redundant writes are
  harmless). The WS GPIO write must apply to the byte **starting now**, whereas the byte
  loaded into `UDR` is for the **next** byte (the hardware double-buffering contract).
- Underrun: if the read index catches the write index, send zeros and increment a counter
  (print it from the main loop for debugging).
- ISR safety: nothing else may keep interrupts disabled for long (I2C driver does not).
- Verify cycle counts by disassembling the ISR and counting (the previous review did this
  with `avr-gcc -S`); don't estimate.

### 8.4 Initialization notes
- Datasheet MSPIM init order (ATmega1284P datasheet, USART in SPI mode "Initialization"):
  set `UBRR=0`, set the XCK pin as output, set `UMSEL=11` (+ mode bits), enable the transmitter,
  **then write the real baud-rate value**. The reference code wrote `UBRR` *before* enabling TX,
  which may not match. **Check the datasheet section and follow it.**
- First byte: the very first byte written goes out immediately (empty pipeline), shifting
  framing by one byte for the first frame only; prime the pipeline (write byte 0 directly,
  then enable `UDRIE`) so the first frame is aligned.
- Do not enable the receiver (`RXEN`); `RXD` is not used.
- Start BCLK/WS **before** `tas5805m_init()` takes the chip to Play, and keep it free-running.

### 8.5 USART contention (decide with the user)
The previous debug console and the planned I2S both default to **USART0** in the user's
code (`uart.c` is written for USART0, because the programming adapter uses PD0/PD1).
USART0 cannot be both a console and the I2S engine. Options (depends on how the user wired
the amp, section 2):
- I2S on **USART1** (XCK1 = PD4, TXD1 = PD3); keep USART0 as console + bootloader. Or
- I2S on **USART0** (XCK0 = PB0, TXD0 = PD1) and move the console to USART1 (TXD1 = PD3,
  needs a second UART adapter) or drop console output during playback. Note PD1 (TXD0) is
  also the programming adapter's RX net, so the audio bitstream appears on the adapter's RX
  line while the adapter is attached.
The ATmega1284P also has a **separate hardware SPI peripheral** (PB4-PB7) that stays free
for the SD card regardless.

### 8.6 How to verify
- No-hardware: compile (`-Wall -Wextra`), disassemble the ISR and count cycles,
  and run a **tick-by-tick Python model** of the UDR->shift-register double buffer
  (one was built earlier: it fed a distinguishable pattern 0x1234/0x5678 and checked
  MSB-first order, mono duplication, WS flipping exactly on word boundaries).
  **simavr does not emulate USART MSPIM** (no XCK/TXD toggling), so it cannot validate the
  waveform; it can only check boot flow and that nothing hangs.
- With hardware: logic analyzer/scope on BCLK, WS, SDATA. Expected at UBRR=6 / 16 MHz:
  BCLK 1.1429 MHz, WS 35.714 kHz at 50 % duty, SDATA stable at BCLK rising edges, WS
  edges aligned with the first data bit (LJ).
- Without a scope or speaker: after Play, read `CHAN_FAULT`, `GLOBAL_FAULT1/2`, `OT_WARNING`
  (expect 0x00), and read `FS_MON` / `BCK_MON` (0x37/0x38) and print them raw (bit meanings are
  not confirmed; compare with the datasheet map, and check they change/settle once I2S runs and
  that they report a different state with clocks stopped). A persisting clock fault with
  BCLK running means format/ratio/rate mismatch.

---

## 9. Task list (suggested order, each with acceptance criteria)

0. **Ask the questions in section 10.** Do not proceed on the UNKNOWN items.
1. **Foundations/cleanup.** Create the module layout (section 4), move amp-specific code out
   of `main.c`, apply the I2C fix list (section 6), harden the Makefile (section 3).
   *Accept:* clean build with `-Wall -Wextra -Wstrict-prototypes -Wmissing-prototypes`,
   no behavior change, the existing bus scan + register round-trip still pass on hardware.
2. **TAS5805M module:** `tas5805m_regs.h`, `tas5805m.c/.h` with PDN pulse, `write_reg`,
   `read_reg`, `init()` (sequence in Appendix B, PBTL, address 0x2C), `set_volume`, `set_mute`,
   `read_faults`, `clear_faults`; FAULT-pin handling if wired.
   *Accept:* on hardware, init returns OK on every write, `DEVICE_CTRL_2` reads back the
   requested state, faults are readable. (Expect a clock fault if Play is reached without
   I2S running.)
3. **I2S module** per section 8 (rate >= 32 kHz, lean ISR, ring buffer, producer in the main
   loop, sine tone as the first source). *Accept:* ISR disassembly cycle count <= budget with
   margin; Python model passes; on hardware (scope/LA) expected BCLK/WS/SDATA; with I2S
   running the chip reports no clock fault in Play.
4. **Integrated bring-up `main.c`:** board init -> console -> PDN pulse -> I2C -> start I2S
   -> `tas5805m_init()` -> print faults/FS_MON/BCK_MON -> idle loop servicing the buffer.
5. Later (not now): speaker bring-up with the safety checklist, volume control, FAULT-pin
   driven diagnostics, SD card over hardware SPI + FAT + WAV decode with ring-buffer refill,
   optional interrupt-driven I2C.

---

## 10. Questions to ask the user before coding

1. Which MCU pins are the amp's BCLK/SCLK, LRCLK/WS and SDIN wired to? (Which USART?)
2. Is the amp's FAULT (ADR/FAULT) line wired to an MCU pin? Which?
3. Is a second USB-UART available for a console on USART1, or should console output stop
   during playback?
4. Do they have a logic analyzer/scope? A multimeter?
5. Are they willing to change the crystal (18.432 or 20 MHz) for exact audio rates, or
   staying at 16 MHz (35.714 kHz)?
6. Speaker: impedance, power rating, and when it will be connected (PBTL wiring + min-load check first).
7. Do they want to write the I2S ISR themselves (learning) or have the agent write it?
   (They have said they want to implement things themselves; confirm the split.)

---

## 11. Documents/sources

- TI TAS5805M datasheet: https://www.ti.com/lit/ds/symlink/tas5805m.pdf
- Reference ESP32 driver (register addresses, init table): https://github.com/sonocotta/esp32-tas5805m-dac
- Earlier reference implementation (bring-up milestone zip `tas5805m-atmega1284p.zip`, simulated only,
  still defaults to 16 kHz and address 0x2D, both need updating) and the project note
  `claude/tas5805m-atmega1284p-bringup.md` in the Claude project "Atmega1284p TAS5805M Library Bare metal".
- Facts first confirmed this session by reading the datasheet: PVDD 4.5-26.4 V, DVDD 1.62-3.63 V,
  fS 32-96 kHz, BCLK ratios 32/64 fS for I2S/LJ/RJ.

---
# Appendix A — user's current I2C driver (authoritative = user's repo)

```c
// includes/i2c.h
#pragma once
#include <stdint.h>

typedef enum {
  I2C_ERROR_OK = 0,
  I2C_ERROR_START_FAILED = 1,
  I2C_ERROR_WRITE_ADDRESS_FAILED = 2,
  I2C_ERROR_WRITE_DATA_FAILED = 3,
  I2C_ERROR_READ_ADDRESS_FAILED = 4,
  I2C_ERROR_TIMEOUT = 5,
} i2c_error_t;

void        i2c_init(uint8_t bdiv);
i2c_error_t i2c_wait(void);
uint8_t     i2c_status(void);
i2c_error_t i2c_start(void);
i2c_error_t i2c_stop(void);
i2c_error_t i2c_write_address(uint8_t address);
i2c_error_t i2c_write_data(uint8_t data);
i2c_error_t i2c_read_adress(uint8_t address);
i2c_error_t i2c_read_nack(uint8_t *data);
i2c_error_t i2c_read_ack(uint8_t *data);
```

```c
// srcs/i2c/i2c.c
#include "i2c.h"

#include <avr/io.h>
#include <avr/sfr_defs.h>
#include <util/twi.h>

#define I2C_TIMEOUT 100

void i2c_init(uint8_t bdiv) {
  TWSR = 0;
  TWBR = bdiv;
}

i2c_error_t i2c_wait(void) {
  uint8_t timeout = I2C_TIMEOUT;
  while (!(TWCR & _BV(TWINT)) && timeout > 0) {
    timeout--;
  }
  if (timeout == 0) {
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

uint8_t i2c_status(void) {
  return TWSR & 0xF8;
}

i2c_error_t i2c_start(void) {
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWSTA);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  uint8_t status = i2c_status();
  if (status != TW_START && status != TW_REP_START) {
    return I2C_ERROR_START_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_stop(void) {
  uint8_t timeout = I2C_TIMEOUT;
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWSTO);
  while (TWCR & _BV(TWSTO) && timeout > 0) {
    timeout--;
  }
  if (timeout == 0) {
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_address(uint8_t address) {
  TWDR = (uint8_t)((address << 1) | TW_WRITE);
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MT_SLA_ACK) {
    return I2C_ERROR_WRITE_ADDRESS_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_data(uint8_t data) {
  TWDR = data;
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MT_DATA_ACK) {
    return I2C_ERROR_WRITE_DATA_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_adress(uint8_t address) {
  TWDR = (uint8_t)((address << 1) | TW_READ);
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MR_SLA_ACK) {
    return I2C_ERROR_READ_ADDRESS_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_nack(uint8_t *data) {
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  *data = TWDR;
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_ack(uint8_t *data) {
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWEA);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  *data = TWDR;
  return I2C_ERROR_OK;
}
```

# Appendix B — TAS5805M init sequence (reference; PBTL; use addr 0x2C; SAP_CTRL1 bits unverified)

```c
static const tas5805m_step_t INIT_SEQUENCE[] = {
    { TAS5805M_REG_PAGE,          0x00 },
    { TAS5805M_REG_BOOK,          0x00 },
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { TAS5805M_REG_RESET_CTRL,    0x11 }, /* reset registers + DSP core */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { STEP_DELAY_MS,              10 },
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_DEEP_SLEEP },
    { 0x46,                       0x01 }, /* factory-recommended, undocumented in public map */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { TAS5805M_REG_ADR_PIN_CONFIG,0x0B },
    { TAS5805M_REG_ADR_PIN_CTRL,  0x01 },
    { 0x7D,                       0x11 }, /* factory-recommended, undocumented in public map */
    { 0x7E,                       0xFF }, /* factory-recommended, undocumented in public map */
    { TAS5805M_REG_PAGE,          0x01 },
    { 0x51,                       0x05 }, /* page-1 clock trim, factory-recommended */
    { TAS5805M_REG_PAGE,          0x00 },
    { TAS5805M_REG_BOOK,          0x00 },
    { TAS5805M_REG_DEVICE_CTRL_1, TAS_DEVICE_CTRL_1_INIT }, /* BTL or PBTL per config.h, default PWM modulation/rate */
    { TAS5805M_REG_SDOUT_SEL,     0x00 },
    { TAS5805M_REG_SAP_CTRL1,     TAS5805M_SAP_FMT_LJ | TAS5805M_SAP_WLEN_16 },
    { TAS5805M_REG_DIG_VOL_CTRL,  TAS5805M_VOLUME_0DB },
    { TAS5805M_REG_ANA_CTRL,      0x00 },
    { TAS5805M_REG_AGAIN,         0x00 }, /* 0 dB analog gain */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_PLAY },
    { TAS5805M_REG_FAULT_CLEAR,   TAS5805M_ANALOG_FAULT_CLEAR },
};
```

# Appendix C — reference I2S ISR (MUST be redesigned: 16 kHz invalid, ~100 cycles/byte overhead too high)

```c
#include "i2s_usart.h"
#include "config.h"

#include <avr/io.h>
#include <avr/interrupt.h>
#include <stddef.h>

/*
 * Frame layout emitted, 4 bytes per stereo frame (16-bit words):
 *   frame_pos 0: L MSB   (WS -> HIGH here, "left" slot begins)
 *   frame_pos 1: L LSB
 *   frame_pos 2: R MSB   (WS -> LOW here, "right" slot begins)
 *   frame_pos 3: R LSB
 *
 * Hardware timing rule this ISR relies on (see i2s_usart.h for the
 * long version): the UDRE interrupt fires at the exact instant the
 * byte we previously queued STARTS shifting out on the wire. So:
 *   - the WS pin, a plain immediate GPIO write, is set *now* for the
 *     byte that is starting *now* (frame_pos) - that's correct in
 *     real time.
 *   - UDR must be loaded *now* with the data for the *next* byte
 *     (frame_pos+1), because the byte for frame_pos itself was
 *     already latched into the shift register one interrupt ago.
 * That means the sample fetch has to happen one byte-time ahead of
 * when its word-select edge occurs, which is why it's done in the
 * frame_pos==3 case below (preparing frame_pos==0 of the *next*
 * frame).
 */

static volatile uint16_t s_cur_sample_bits;
static volatile uint8_t s_frame_pos;
static i2s_sample_source_t s_source;

static inline void ws_set_left(void)  { I2S_WS_PORT |=  (1 << I2S_WS_BIT); }
static inline void ws_set_right(void) { I2S_WS_PORT &= (uint8_t)~(1 << I2S_WS_BIT); }

ISR(USART0_UDRE_vect)
{
    switch (s_frame_pos) {
    case 0: /* L MSB starting now */
        ws_set_left();
        UDR0 = (uint8_t)(s_cur_sample_bits & 0xFF); /* queue L LSB */
        break;
    case 1: /* L LSB starting now */
        UDR0 = (uint8_t)(s_cur_sample_bits >> 8);   /* queue R MSB (mono: same sample) */
        break;
    case 2: /* R MSB starting now */
        ws_set_right();
        UDR0 = (uint8_t)(s_cur_sample_bits & 0xFF); /* queue R LSB */
        break;
    case 3: /* R LSB starting now */
        s_cur_sample_bits = (uint16_t)(s_source ? s_source() : 0);
        UDR0 = (uint8_t)(s_cur_sample_bits >> 8);   /* queue next frame's L MSB */
        break;
    }
    s_frame_pos = (uint8_t)((s_frame_pos + 1) & 0x03);
}

void i2s_init(uint32_t sample_rate_hz, i2s_sample_source_t source)
{
    s_source = source;
    s_frame_pos = 0;
    s_cur_sample_bits = 0;

    /* BCLK = 32 * fs (16 bits x 2 channels, no MCLK needed - the
     * TAS5805M derives its internal clocks from BCLK via PLL). */
    uint32_t bclk_hz = sample_rate_hz * 32UL;
    uint16_t ubrr = (uint16_t)((F_CPU / (2UL * bclk_hz)) - 1UL);

    /* XCK0 (PB0) and TXD0 (PD1) must be outputs for master mode. */
    DDRB |= (1 << PB0);
    DDRD |= (1 << PD1);
    I2S_WS_DDR |= (1 << I2S_WS_BIT);
    ws_set_right(); /* idle low */

    UBRR0H = (uint8_t)(ubrr >> 8);
    UBRR0L = (uint8_t)(ubrr & 0xFF);

    /* Master SPI mode (UMSEL01:0 = 11), SPI mode 0 equivalent:
     * UCPOL0=0 -> data (TXD0) changes on the falling BCLK edge and is
     * stable well before the rising edge, which is when a standard
     * I2S/LJ receiver like the TAS5805M samples it. UCPHA0=0,
     * UDORD0=0 (MSB first). */
    UCSR0C = (1 << UMSEL01) | (1 << UMSEL00);
    UCSR0B = (1 << TXEN0);
}

void i2s_start(void)
{
    /* Note: because UDR0/the shift register are both idle at this
     * point, the very first byte written from the ISR goes out
     * immediately instead of one byte-time later as it does once
     * steady state is reached. That shifts framing by one byte for
     * the first frame only (worth at most one silent/glitchy frame
     * at power-up) and then self-corrects permanently - harmless for
     * this bring-up use case. */
    s_frame_pos = 0;
    UCSR0B |= (1 << UDRIE0);
}

void i2s_stop(void)
{
    UCSR0B &= (uint8_t)~(1 << UDRIE0);
}
```

# Appendix D — current main.c (bring-up tests; i2c_roundtrip_test + i2c_bus_scan proven on HW)

```c
#include <avr/io.h>
#include <util/delay.h>

#include "i2c.h"
#include "uart.h"

#define I2C_BDIV 72 /* 100kHz SCL @ 16MHz, prescaler=1 */

#define TAS_ADDR 0x2C /* confirmed via bus scan - NOT 0x2D */
#define TAS_REG_DIG_VOL_CTRL 0x4C
#define TAS_REG_RESET_CTRL   0x01
#define TAS_REG_DEVICE_CTRL_2 0x03
#define TAS_REG_DIE_ID        0x67

#define TAS_STATE_DEEP_SLEEP 0x00
#define TAS_STATE_HIZ        0x02

#define TAS_PDN_DDR  DDRC
#define TAS_PDN_PORT PORTC
#define TAS_PDN_BIT  PC2

static void jtag_disable(void) {
  /* PC2-PC5 are also the JTAG pins on this chip. If JTAG is enabled,
   * it owns these pins regardless of DDRC/PORTC - this hands them
   * back to normal GPIO. Protected bit: must be written twice. */
  MCUCR |= (1 << JTD);
  MCUCR |= (1 << JTD);
}

static void tas_power_up(void) {
  TAS_PDN_DDR |= (1 << TAS_PDN_BIT);
  TAS_PDN_PORT &= (uint8_t)~(1 << TAS_PDN_BIT); /* hold in shutdown */
  _delay_ms(20);
  TAS_PDN_PORT |= (1 << TAS_PDN_BIT);            /* release */
  _delay_ms(100);                                /* let it settle */
}

static void print_err(const char *label, i2c_error_t err) {
  uart_print(label);
  uart_print(" -> 0x");
  uart_print_hex8((uint8_t)err);
  uart_print("\r\n");
}

/* Write/read round trip on DIG_VOL_CTRL (safe: plain R/W register,
 * no audible effect since I2S isn't running). Proves both I2C
 * directions on real hardware, not just the address-ACK the scan
 * already exercised. */
static void i2c_roundtrip_test(void) {
  uint8_t written = 0xAB;
  uint8_t readback = 0x00;

  uart_print("\r\n--- write/read round-trip on DIG_VOL_CTRL (0x4C) ---\r\n");

  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(TAS_REG_DIG_VOL_CTRL);
  if (err == I2C_ERROR_OK) err = i2c_write_data(written);
  i2c_stop();
  print_err("write phase", err);

  if (err == I2C_ERROR_OK) {
    err = i2c_start(); /* repeated start to switch to read */
    if (err == I2C_ERROR_OK) err = i2c_read_adress(TAS_ADDR); /* SLA+R only - no write_address here */
    if (err == I2C_ERROR_OK) err = i2c_read_nack(&readback);
    i2c_stop();
    print_err("read phase", err);

    uart_print("wrote 0x");
    uart_print_hex8(written);
    uart_print(", read back 0x");
    uart_print_hex8(readback);
    uart_print(readback == written ? "  -> MATCH\r\n" : "  -> MISMATCH\r\n");
  }
}

static i2c_error_t tas_write_reg(uint8_t reg, uint8_t value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_write_data(value);
  i2c_stop();
  return err;
}

static i2c_error_t tas_read_reg(uint8_t reg, uint8_t *value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_start(); /* repeated start */
  if (err == I2C_ERROR_OK) err = i2c_read_adress(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_read_nack(value);
  i2c_stop();
  return err;
}

static void tas_reset_ctrl_test(void) {
  uart_print("\r\n--- RESET_CTRL self-clear test ---\n");

  i2c_error_t err = tas_write_reg(TAS_REG_RESET_CTRL, 0x11);
  print_err("write RESET_CTRL=0x11", err);

  _delay_ms(5); /* give the reset a moment to complete */

  uint8_t readback = 0xFF;
  err = tas_read_reg(TAS_REG_RESET_CTRL, &readback);
  print_err("read RESET_CTRL", err);
  uart_print("RESET_CTRL now reads 0x");
  uart_print_hex8(readback);
  uart_print(readback == 0x00 ? "  -> self-cleared OK\r\n" : "  -> NOT cleared\r\n");
}

static void tas_state_transition_test(void) {
  uart_print("\r\n--- DEVICE_CTRL_2 state transitions ---\r\n");

  uint8_t readback;
  i2c_error_t err;

  err = tas_write_reg(TAS_REG_DEVICE_CTRL_2, TAS_STATE_DEEP_SLEEP);
  print_err("write DEEP_SLEEP", err);
  err = tas_read_reg(TAS_REG_DEVICE_CTRL_2, &readback);
  uart_print("readback 0x");
  uart_print_hex8(readback);
  uart_print(readback == TAS_STATE_DEEP_SLEEP ? "  -> OK\r\n" : "  -> MISMATCH\r\n");

  err = tas_write_reg(TAS_REG_DEVICE_CTRL_2, TAS_STATE_HIZ);
  print_err("write HIZ", err);
  err = tas_read_reg(TAS_REG_DEVICE_CTRL_2, &readback);
  uart_print("readback 0x");
  uart_print_hex8(readback);
  uart_print(readback == TAS_STATE_HIZ ? "  -> OK\r\n" : "  -> MISMATCH\r\n");
}

static void tas_die_id_test(void) {
  uart_print("\r\n--- DIE_ID read ---\r\n");
  uint8_t id = 0;
  i2c_error_t err = tas_read_reg(TAS_REG_DIE_ID, &id);
  print_err("read DIE_ID", err);
  uart_print("DIE_ID = 0x");
  uart_print_hex8(id);
  uart_print("\r\n");
}

static void i2c_bus_scan(void) {
  uart_print("\r\n--- I2C bus scan ---\r\n");
  uint8_t found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    i2c_error_t err = i2c_start();
    if (err == I2C_ERROR_OK) {
      err = i2c_write_address(addr);
    }
    i2c_stop();

    if (err == I2C_ERROR_OK) {
      uart_print("Found device at 0x");
      uart_print_hex8(addr);
      uart_print("\r\n");
      found++;
    }
  }
  uart_print("--- scan done, ");
  uart_print_hex8(found);
  uart_print(" device(s) found ---\r\n");
}

int main(void) {
  jtag_disable();
  uart_init();
  tas_power_up();
  i2c_init(I2C_BDIV);

  i2c_roundtrip_test();
  tas_reset_ctrl_test();
  tas_state_transition_test();
  tas_die_id_test();
  i2c_bus_scan();

  for (;;) { /* reset to run again */ }
}
```

# Appendix E — register header from reference

```c
/*
 * tas5805m_regs.h - TAS5805M control-port register map (Book 0 / Page 0
 * unless noted). Addresses taken from the TI datasheet
 * (https://www.ti.com/lit/ds/symlink/tas5805m.pdf) and cross-checked
 * against the sonocotta/esp32-tas5805m-dac reference driver
 * (https://github.com/sonocotta/esp32-tas5805m-dac), which was also
 * the source for the known-good minimal startup register sequence
 * used in tas5805m.c.
 *
 * NOTE on SAP_CTRL1 (0x33): the automated fetch of the datasheet used
 * to write this library was truncated before the full bit-level
 * register map (section 8) was reached, so the exact bit encodings
 * for TAS5805M_SAP_CTRL1_FMT_LJ / TAS5805M_SAP_CTRL1_WLEN_16 below are
 * based on the register layout that is standard across TI's TAS58xx/
 * TAS57xx "SAP" (Serial Audio Port) family rather than a page/line
 * citation from this exact chip's datasheet. If audio comes out
 * distorted rather than silent/absent, this is the first thing to
 * double-check against the full datasheet's register map table.
 */
#ifndef TAS5805M_REGS_H
#define TAS5805M_REGS_H

#define TAS5805M_REG_PAGE              0x00
#define TAS5805M_REG_BOOK              0x7F

#define TAS5805M_REG_RESET_CTRL        0x01
#define TAS5805M_REG_DEVICE_CTRL_1     0x02
#define TAS5805M_REG_DEVICE_CTRL_2     0x03
#define TAS5805M_REG_SIG_CH_CTRL       0x28
#define TAS5805M_REG_CLOCK_DET_CTRL    0x29
#define TAS5805M_REG_SDOUT_SEL         0x30
#define TAS5805M_REG_I2S_CTRL          0x31
#define TAS5805M_REG_SAP_CTRL1         0x33
#define TAS5805M_REG_SAP_CTRL2         0x34
#define TAS5805M_REG_SAP_CTRL3         0x35
#define TAS5805M_REG_FS_MON            0x37
#define TAS5805M_REG_BCK_MON           0x38
#define TAS5805M_REG_CLKDET_STATUS     0x39
#define TAS5805M_REG_DIG_VOL_CTRL      0x4C
#define TAS5805M_REG_DIG_VOL_CTRL2     0x4E
#define TAS5805M_REG_DIG_VOL_CTRL3     0x4F
#define TAS5805M_REG_AUTO_MUTE_CTRL    0x50
#define TAS5805M_REG_AUTO_MUTE_TIME    0x51
#define TAS5805M_REG_ANA_CTRL          0x53
#define TAS5805M_REG_AGAIN             0x54
#define TAS5805M_REG_ADR_PIN_CTRL      0x60
#define TAS5805M_REG_ADR_PIN_CONFIG    0x61
#define TAS5805M_REG_DSP_MISC          0x66
#define TAS5805M_REG_DIE_ID            0x67
#define TAS5805M_REG_POWER_STATE       0x68
#define TAS5805M_REG_AUTOMUTE_STATE    0x69
#define TAS5805M_REG_CHAN_FAULT        0x70
#define TAS5805M_REG_GLOBAL_FAULT1     0x71
#define TAS5805M_REG_GLOBAL_FAULT2     0x72
#define TAS5805M_REG_OT_WARNING        0x73
#define TAS5805M_REG_FAULT_CLEAR       0x78

/* DEVICE_CTRL_2 [1:0] - operating state */
#define TAS5805M_STATE_DEEP_SLEEP      0x00
#define TAS5805M_STATE_SLEEP           0x01
#define TAS5805M_STATE_HIZ             0x02
#define TAS5805M_STATE_PLAY            0x03
/* Bit 3 (0x08) ORed with the above = software mute */
#define TAS5805M_STATE_MUTE_BIT        0x08

/* DEVICE_CTRL_1 bit 2 - BTL (0) vs PBTL (1) output stage wiring */
#define TAS5805M_DEVICE_CTRL_1_PBTL    (1 << 2)

/* FAULT_CLEAR */
#define TAS5805M_ANALOG_FAULT_CLEAR    0x80

/* Digital volume: 0x00 = +24 dB ... 0x30 (48) = 0 dB ... 0xFF = mute.
 * See tas5805m_set_volume() in tas5805m.c. */
#define TAS5805M_VOLUME_0DB            0x30
#define TAS5805M_VOLUME_MUTE           0xFF

/* SAP_CTRL1 (0x33): [5:4] audio format, [1:0] word length.
 * See the header comment above re: confidence level on these bits. */
#define TAS5805M_SAP_FMT_I2S           (0x0 << 4)
#define TAS5805M_SAP_FMT_TDM           (0x1 << 4)
#define TAS5805M_SAP_FMT_RJ            (0x2 << 4)
#define TAS5805M_SAP_FMT_LJ            (0x3 << 4)
#define TAS5805M_SAP_WLEN_16           0x0
#define TAS5805M_SAP_WLEN_20           0x1
#define TAS5805M_SAP_WLEN_24           0x2
#define TAS5805M_SAP_WLEN_32           0x3

#endif /* TAS5805M_REGS_H */
```

# Appendix F — Makefile (reference project; adapt: SRCS list, -I includes/, urclock flash line from section 3)

```make
# Makefile for the TAS5805M ATmega1284P bring-up firmware.
#
# Build:
#   make                      # builds build/firmware.hex
# Flash (edit PROGRAMMER/PORT for your hardware, or override on the
# command line, e.g. `make flash PROGRAMMER=usbasp`):
#   make flash
#
# F_CPU must match your actual crystal/resonator.

MCU        ?= atmega1284p
F_CPU      ?= 16000000UL
PROGRAMMER ?= arduino
PORT       ?= /dev/ttyUSB0
BAUD       ?= 115200

SRC_DIR    := src
INC_DIR    := include
BUILD_DIR  := build

SOURCES    := $(wildcard $(SRC_DIR)/*.c)
OBJECTS    := $(patsubst $(SRC_DIR)/%.c,$(BUILD_DIR)/%.o,$(SOURCES))
DEPS       := $(OBJECTS:.o=.d)

CC         := avr-gcc
OBJCOPY    := avr-objcopy
SIZE       := avr-size

CFLAGS     := -mmcu=$(MCU) -DF_CPU=$(F_CPU) -I$(INC_DIR) \
              -Os -std=gnu11 -Wall -Wextra \
              -ffunction-sections -fdata-sections \
              -MMD -MP
LDFLAGS    := -mmcu=$(MCU) -Wl,--gc-sections

TARGET     := $(BUILD_DIR)/firmware

.PHONY: all clean flash size

all: $(TARGET).hex size

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/%.o: $(SRC_DIR)/%.c | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c $< -o $@

$(TARGET).elf: $(OBJECTS)
	$(CC) $(LDFLAGS) $(OBJECTS) -o $@

$(TARGET).hex: $(TARGET).elf
	$(OBJCOPY) -O ihex -R .eeprom $< $@

size: $(TARGET).elf
	$(SIZE) --mcu=$(MCU) --format=avr $(TARGET).elf

flash: $(TARGET).hex
	avrdude -c $(PROGRAMMER) -p $(MCU) -P $(PORT) -b $(BAUD) -U flash:w:$(TARGET).hex:i

clean:
	rm -rf $(BUILD_DIR)

-include $(DEPS)
```

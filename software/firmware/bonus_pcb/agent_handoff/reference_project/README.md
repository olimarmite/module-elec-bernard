# TAS5805M bare-metal library for ATmega1284P

A from-scratch, no-Arduino-core, no-HAL driver for the TI TAS5805M
Class-D amplifier, built for the ATmega1284P. This first milestone is
deliberately narrow: **bring up I2C, bring up an I2S-like audio feed
from the USART hardware, and confirm the wiring works by playing a
440 Hz test tone in mono.** Real audio (SD card + WAV/MP3 decode) is
the next step once this is solid - see "Where to go from here" below.

## What's in the box

```
include/
  config.h          <- edit this first: pins, sample rate, I2C address
  twi.h
  uart_debug.h
  i2s_usart.h
  tas5805m.h
  tas5805m_regs.h
src/
  twi.c             I2C (TWI) master driver: init, read/write regs, bus scan
  uart_debug.c       USART1 debug console (separate from the audio USART)
  i2s_usart.c        I2S-style clock/data generator using USART0 in Master SPI mode
  tas5805m.c         TAS5805M power-up + register init + volume/mute/fault API
  sine_table.h       256-point sine lookup table for the test tone
  main.c             Bring-up firmware: I2C scan -> start I2S clock -> init amp -> report faults
Makefile
```

## Wiring

| Signal | ATmega1284P pin | Notes |
|---|---|---|
| SCL | PC0 (TWI, fixed) | needs a pull-up (~4.7k) to 3.3V if your board doesn't have one |
| SDA | PC1 (TWI, fixed) | same |
| BCLK (SCLK) | PB0 (XCK0, fixed) | I2S bit clock, driven by USART0 hardware |
| SDIN | PD1 (TXD0, fixed) | I2S audio data, driven by USART0 hardware |
| LRCLK (WS) | PB1 (any free pin, see `config.h`) | word-select, software-driven |
| PDN | PB2 (any free pin, see `config.h`) | power-down/reset; MUST be driven high to enable the chip |
| FAULT | PB3 (any free pin, optional) | active-low fault flag, wired with a pull-up |
| GND | GND | common ground between MCU and amp board - don't skip this |

USART0's clock pin (XCK0) and data pin (TXD0) are fixed by the
ATmega1284P silicon - they can't be moved without picking a different
USART. LRCLK/PDN/FAULT are plain GPIOs and can be reassigned freely in
`config.h`.

The debug console uses **USART1** (TXD1 = PD3) at the baud rate set by
`DEBUG_UART_BAUD` in `config.h` (38400 by default) - hook a USB-serial
adapter there to watch the bring-up log. USART1 is completely separate
from USART0, so debug prints never glitch the audio clock.

Power: TAS5805M breakout boards typically want PVDD (the amp supply,
commonly 12-24V for real power, but many boards run down to ~8V or
even off USB 5V at reduced output) and a separate logic supply
(usually 3.3V, matching the ATmega1284P's I/O level on most boards -
**check your specific board's logic voltage before wiring SDA/SCL/etc
directly**; if the board's control-port I/O is not 3.3V/5V tolerant
with your MCU's supply, use a level shifter).

## Output wiring: BTL vs PBTL

`config.h`'s `TAS_OUTPUT_PBTL` selects which output-stage mode the
register init sequence configures. **This has to match your physical
wiring**, not just be picked for convenience:

- `TAS_OUTPUT_PBTL 0` - normal BTL: each internal H-bridge drives its
  own speaker (stereo-capable, lower power per channel).
- `TAS_OUTPUT_PBTL 1` (the current default in this project, since it's
  wired this way) - both H-bridges paralleled into one higher-current
  mono output. More power to a single speaker, but: follow TI's actual
  PBTL connection diagram for how OUT_A/OUT_B combine (don't guess a
  parallel combination), and check the datasheet's PBTL power/impedance
  table for the minimum speaker impedance it supports - it's not
  necessarily the same minimum as BTL mode, since paralleling the
  bridges changes the current each one sees for a given load.

Side effect worth knowing if you're following along in the code: in
PBTL mode the chip only ever reads the **Left** slot of the I2S frame
per the datasheet - the Right slot is still shifted out (frame timing
is unchanged) but its content is ignored by the hardware. This
project's `i2s_usart.c` still duplicates the mono sample into both
slots anyway, which is harmless under PBTL and is what makes both
outputs carry the signal if `TAS_OUTPUT_PBTL` is ever set back to 0.

## I2C address

The TAS5805M's 7-bit I2C address is set by a resistor on its ADR pin
(different boards ship different resistors, so this varies). Rather
than guessing, `main.c` runs a full bus scan at boot and prints every
address that answers - watch the debug console and set
`TAS5805M_I2C_ADDR` in `config.h` to whatever shows up. If the scan
finds exactly one device, the firmware uses it automatically even
before you update the config.

## Building

Requires `gcc-avr`, `avr-libc`, `binutils-avr` (on Debian/Ubuntu:
`apt install gcc-avr avr-libc binutils-avr`).

```sh
make                      # builds build/firmware.hex
make F_CPU=20000000UL     # if your crystal isn't 16 MHz
make flash PROGRAMMER=usbasp PORT=/dev/ttyUSB0
```

`make flash` calls `avrdude` - install it separately and adjust
`PROGRAMMER`/`PORT`/`BAUD` for whatever programmer you're using
(usbasp, arduino-as-isp, avrispmkii, etc). If you'd rather flash with
your own tool/IDE, just point it at `build/firmware.hex`.

## What the test firmware does

1. Brings up the debug UART and prints a banner.
2. Releases PDN, initialises I2C, and **scans the whole bus**,
   printing every address that ACKs. This step alone validates
   SDA/SCL/GND/PDN wiring, independent of anything audio-related - if
   nothing shows up here, don't bother looking at the I2S signals yet.
3. Starts the I2S clock (BCLK + WS via USART0, running continuously)
   with a generated 440 Hz sine wave, mono (identical sample on both
   the left and right slot).
4. Runs the TAS5805M register init sequence over I2C and puts the chip
   into PLAY state.
5. Loops forever, reading and printing the fault/status registers once
   a second.

If you hear the tone, the full chain (control port, audio port, amp,
speaker) is verified working, and you're ready to feed it real PCM
instead of a sine table.

## Troubleshooting order

1. **No I2C devices found in the scan** - check SDA/SCL wiring, that
   there's a pull-up on each line, common ground, and that PDN is
   actually reaching the amp (measure it - it should go high about
   20ms after boot).
2. **I2C found, but init reports NAKed writes** - wrong address in
   `config.h` (use whatever the scan reported), or the chip dropped
   off the bus during its own reset (check PDN timing / power supply
   sag).
3. **Init succeeds, but the fault registers report something** -
   `tas5805m_read_faults()` result is decoded from
   `TAS5805M_REG_CHAN_FAULT` / `GLOBAL_FAULT1` / `GLOBAL_FAULT2` /
   `OT_WARNING` (see the TAS5805M datasheet §7.5 for the bit meanings,
   e.g. PVDD under/over-voltage, clock fault, over-temp). A **clock
   fault** here usually means the I2S timing isn't being recognised -
   double check BCLK is actually toggling (scope PB0) and that WS
   (PB1) is toggling at the sample rate.
4. **No faults, but no sound** - check speaker wiring, check PVDD is
   actually powered (not just the logic supply), and try
   `tas5805m_set_volume()` with a louder raw value (lower = louder;
   `TAS5805M_VOLUME_0DB` is 0x30).
5. **Sound present but distorted/noisy** - most likely the I2S word
   format. This library configures the chip for 16-bit
   **left-justified** framing (`SAP_CTRL1 = 0x33`) to match exactly
   what the USART-based generator produces. See the confidence note in
   `tas5805m_regs.h` - the bit-level datasheet register map table
   couldn't be fully retrieved while building this library, so those
   two register fields are based on the standard TI TAS58xx/TAS57xx
   "SAP" convention rather than a confirmed page citation for this
   exact part. If distortion shows up, that register (and the
   `UCPOL0`/`UCPHA0` clock-edge choice in `i2s_usart.c`) are the first
   things to verify against the full datasheet or a logic analyzer.

## How the I2S signal is generated (why USART0?)

The ATmega1284P has no dedicated I2S peripheral. `i2s_usart.c` uses
**USART0 in Master SPI (MSPIM) mode**: this makes the USART hardware
behave like a free-running SPI master, generating a continuous bit
clock on XCK0 (PB0) while shifting data out on TXD0 (PD1) one byte at
a time. Software (an ISR on the "data register empty" interrupt)
keeps feeding it bytes and toggles the WS/LRCLK pin (PB1) exactly on
byte boundaries - which is also exactly where a 16-bit word boundary
falls, so no sub-bit timing tricks are needed. The long version of how
this is synchronised (and why the timing is exact, not
approximate) is written up as comments at the top of `i2s_usart.c`
and `i2s_usart.h`.

No MCLK is needed - the TAS5805M runs an internal PLL off BCLK alone
(confirmed from the datasheet: "3-Wire Digital Audio Interface (No
MCLK Required)").

Because this milestone only needs **mono**, the same sample is written
into both the left and right slot of every frame, which conveniently
sidesteps having to nail down the exact left/right polarity convention
of the WS signal - it doesn't matter yet, since both slots carry
identical audio. That will matter once real stereo content is added.

## Where this came from

- TAS5805M datasheet:
  <https://www.ti.com/lit/ds/symlink/tas5805m.pdf>
- Reference for the register init sequence and general TAS5805M
  control-port behaviour: the ESP32 driver at
  <https://github.com/sonocotta/esp32-tas5805m-dac> (specifically its
  `startup/tas5805m_2.0+minimal.h` table, which is the same "get sound
  out, no DSP/EQ loaded" starting point used here). None of that
  project's ESP-IDF/I2S/DSP-EQ code was reused - only the raw
  register/value pairs, re-verified against the datasheet and adapted
  for a from-scratch AVR control port.

## Where to go from here

- **Real audio from an SD card**: add an SPI SD card driver + FAT
  filesystem (e.g. FatFs) + a WAV reader, and replace
  `test_tone_next_sample()` in `main.c` with a function that pulls PCM
  samples from a small ring buffer that your main loop refills from
  the card. The I2S ISR's calling contract (fast, non-blocking,
  returns one `int16_t` per call) is already set up for this - the SD
  card reads happen in `main()`'s loop, not in the ISR.
- **True stereo**: feed independent left/right samples in
  `i2s_usart.c` (currently `s_cur_sample_bits` is shared by both
  slots) and decide the WS left/right polarity convention deliberately
  instead of relying on it not mattering.
- **Higher sample rates**: `I2S_SAMPLE_RATE_HZ` in `config.h` can go up
  to the datasheet's supported rates (32/44.1/48/88.2/96 kHz) - just
  make sure the ISR (4 bytes per frame, one interrupt per byte) still
  has enough headroom at your chosen `F_CPU`; 16 kHz was chosen for
  bring-up because it leaves a huge margin.
- **PBTL mode / more power to a single mono speaker**: set
  `TAS5805M_DEVICE_CTRL_1_PBTL` in the `DEVICE_CTRL_1` register write
  in `tas5805m.c`'s init sequence to parallel both amplifier bridges
  into one higher-current mono output (see datasheet §7.4 - "PBTL
  Mode").
- **DSP/EQ**: out of scope here on purpose; the sonocotta repo's
  `eq/` and `startup/*eq*.h` files are a good reference if you want to
  load biquad coefficients later, but that's a large addition best
  done once basic playback is solid.

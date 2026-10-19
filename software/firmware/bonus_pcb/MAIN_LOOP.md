# Bonus board: how the firmware runs

The bonus board plays the SD card through the TAS5805M amp, as a media
source of the main board. This page explains what runs when: the boot, the
main loop, the interrupts, and the timing rules that keep the sound clean.
Protocol details: [`software/docs/API.md`](../../docs/API.md).

## The pieces

```
              interrupts                          main loop
 ┌───────────────────────────────┐   ┌──────────────────────────────────────┐
 │ USART1 UDRE (I2S, asm)        │◄──│ player_update(): SD -> I2S ring      │
 │   one byte of the I2S ring    │   │ link_service_update(): frames, ACK   │
 │   per byte on the wire        │   │ media_update(): commands, MUSIC_STATE│
 │ USART0 RX (link, asm entry)   │──►│   card check, volume                 │
 │   byte into the RX ring       │   │ amp check (every second)             │
 │ TIMER0 COMPA (millis, NOBLOCK)│   │ watchdog fed                         │
 └───────────────────────────────┘   └──────────────────────────────────────┘
```

| Module | File | Role |
|---|---|---|
| I2S | `lib/srcs/drivers/i2s.c` | USART1 as SPI master (SCLK, SDIN) + Timer1 (LRCLK); 256-byte ring sent by an asm interrupt |
| UART | `lib/srcs/drivers/uart.c` | USART0 to the main: RX ring filled by an interrupt, TX polled |
| Time | `lib/srcs/drivers/time.c` | `millis()` / `millis_since()`, Timer0 1 ms |
| I2C, SPI | `lib/srcs/drivers/i2c.c`, `spi.c` | buses to the amp and the SD card, every wait with a time-out |
| TAS5805M | `lib/srcs/devices/tas5805m.c` | amp: power, init, registers, EQ biquads |
| SD | `lib/srcs/devices/sd.c` | card in SPI mode: init, block read, continuous read |
| Link | `srcs/services/link/link.c` | bonus link: frame parser, one frame sent at a time, ACK |
| Playlist | `srcs/services/player/playlist.c` | directory of the raw card written by `bernard sd` (software/pc_companion) |
| Player | `srcs/services/player/player.c` | tracks streamed from the card into the I2S ring |
| Media | `srcs/services/media/media.c` | the main board's commands, music state, card events, volume |
| Main | `srcs/main.c` | boot, amp start-up, the loop |

## Boot

In `main()`, in this order:

1. **Amp off**: `tas5805m_shutdown()` holds PDN low at once. An amp left
   playing by a reset is not reset by a short pulse later.
2. **Watchdog 2 s**: Urboot starts the app with a watchdog reset, which
   leaves the watchdog running; it is set again here.
3. **Timer, link, I2S ring**, then interrupts on.
4. `bonus boot` logged, I2C started.

The amp and the card are started from the loop, not here: the board works
(and answers the main board) without PVDD or without a card.

## The loop

```c
while (1)
{
    service();          // wdr, link_service_update(), player_update()
    media_update();     // commands, card check, MUSIC_STATE
    every second: amp check / start
}
```

**`service()`** is the heartbeat, called as often as possible, also from
inside every blocking wait (`wait_ms()`, `log_wait()`):

- `wdr`: feeds the watchdog.
- `link_service_update()`: sends the next byte of the frame being sent,
  waits for the main's ACK, parses the bytes received (the RX interrupt only
  stores them).
- `player_update()`: keeps the I2S ring full. Playing: reads **at most 64
  bytes** of the card per call (~130 µs) and writes them as frames (the mono
  sample on both I2S slots). Paused or stopped: writes silence.

**`media_update()`**:

- every second, checks the card: none → opens it again (starts paused on
  track 1); paused → reads its CSD to see that it is still there;
- runs the command received from the main (`PLAY`, `PAUSE`, `NEXT`,
  `PREV`, `VOLUME`);
- sends, one frame at a time: a card event if the card came or went, then
  `MUSIC_STATE` on every change and every second.

**Amp check**, every second:

- not started: `tas_start()` (~220 ms, blocking): PDN pulse, the I2S clocks
  started (twice, see below), init up to HiZ, the 3 EQ biquads written **and
  read back**, analog gain, volume and bass shelf, Play. Without PVDD it
  fails silently and is tried again a second later.
- started: if the amp stops answering (PVDD lost), it is started again when
  it comes back.

## Timing rules

### The I2S interrupt must never wait more than ~60 cycles

The ATmega has no I2S: USART1 in SPI master mode shifts the bits (SCLK,
SDIN) and Timer1 toggles LRCLK. The USART holds one byte ahead only: its
interrupt must write the next byte within **~96 cycles** (one byte on the
wire). Later, SCLK stops a moment while LRCLK goes on, and the samples stay
shifted by whole bits until the next `i2s_start()`: **white noise over the
music**, following the volume.

So every other interrupt and every `cli()` must keep interrupts off for at
most ~60 cycles:

| Interrupt | Interrupts off | How |
|---|---|---|
| USART0 RX (link) | ~16 cycles | naked entry in asm: reads `UDR0`, `sei`, then jumps to the body in C |
| TIMER0 COMPA (millis) | ~8 cycles | `ISR_NOBLOCK` |
| `millis()` read | a few cycles | `ATOMIC_BLOCK` around 2 bytes |

The I2S probe (`make I2S_PROBE=1`, see `i2s.h`) measures the LRCLK / data
alignment when a change is suspect. It keeps interrupts off ~144 cycles
itself: only its first measure after a start is reliable.

### The main loop must come back within ~1.5 ms

The I2S ring holds 64 frames, 1.5 ms of sound. If the loop does not refill
it in time, the interrupt sends old data again (an underrun: a click).

- `player_update()` reads one 64-byte chunk per call, never the whole ring:
  a loop "until the ring is full" starved the rest of the loop.
- The SD continuous read never blocks: between two blocks it looks for the
  card's token 8 bytes at a time and returns.
- Known blocking steps: a skip (~1 ms: one directory read), a volume
  change that rewrites the bass shelf (~1 ms of I2C), the amp start-up
  (~220 ms, no music then), opening the card (up to ~1 s, no music then).

### The watchdog: 2 s

Any blocking wait longer than 2 s resets the board. The longest today is
the SD card init (~1 s). Waits go through `millis()` and call `service()`,
never `util/delay.h`.

## The amp start-up, and why it looks odd

- **PDN held low from the very start of `main()`**: a 20 ms pulse alone did
  not reset an amp left in Play.
- **The I2S clocks are started, stopped and started again before the init**:
  after a single clean start the amp stays auto-muted (`AUTOMUTE_STATE`
  0x03, it sees its input as zero) although data comes in. Found on the
  board; the previous firmware did the same without knowing.
- **Nothing plays without the speaker protection**: the 3 fixed EQ biquads
  are read back after their write; a difference fails the start-up.

## Speaker protection

All inside the amp, whatever the source (`includes/speaker.h`,
`includes/speaker_eq.h` generated by `tools/gen_eq.py`):

1. **Power cap**: analog gain `AGAIN` 0x13 (9.88 V peak at full scale for
   the ND91-4 at PVDD 10 V), digital volume never above 0 dB.
2. **Fixed EQ** (BQ1..BQ3): high-pass 35 Hz, Linkwitz transform for the
   sealed box rev D, low-pass 17 kHz.
3. **Bass shelf following the volume** (BQ4): 100 Hz, from -8.5 dB at full
   volume to +4 dB below -12 dB, so the cone stays under 80 % of Xmax.
   When the volume goes up the bass is cut first; when it goes down the
   volume goes down first. The shelf is rewritten only when its gain
   changes (a rewrite clicks).

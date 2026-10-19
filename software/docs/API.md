# Bernard communication API

How the PC, the main board and the bonus board talk to each other: wiring,
both protocols, the byte layouts and the flows that use them.

```
 PC  ──USB (CH340)──  main board (ATmega2560)  ──J10 / J1──  bonus board (ATmega1284P)
     USART0, 250000 8N1         USART1, 250000 8N1             USART0
     "UART API"                 "bonus link"
```

The PC only talks to the main board. The bonus board is reached through it:
its console text is relayed to the PC, and its music is shown and controlled
by the main board.

| Part | Firmware source | PC twin |
|---|---|---|
| UART API (PC ↔ main) | `firmware/main_pcb/srcs/services/api/api_uart.c`, `includes/api_uart.h` | `pc_companion/src/bernard/boards/main.py` (`bernard main`) |
| Bonus link (main ↔ bonus) | `firmware/main_pcb/lib/includes/bonus_link.h` and `firmware/bonus_pcb/includes/bonus_link_protocol.h` (duplicated, kept identical) | `pc_companion/src/bernard/protocol/bonus_link.py` |

**Changing a protocol:** change the C header(s) and the Python twin in the
same commit. Both boards and the PC must agree byte for byte.

All multi-byte numbers are **little endian** (AVR order). Strings are
**ASCII, NUL padded** in fixed fields.

---

## 1. UART API: PC ↔ main board

USART0 of the main board, the USB port, at 250000 baud 8N1 (exact at
16 MHz; on Linux, pyserial needs a workaround for this rate, see
`bernard/serial_port.py`).

### Flow control: one ACK per byte

The main board reads the UART by polling, from its main loop, which can be
busy for a while (screen, LEDs). Its hardware buffer holds only 2 bytes, so:

- **every byte the PC sends is answered by `ACK` (0x06)** once the main
  board has read it;
- the PC keeps **at most 2 bytes unacknowledged** (a window of 2) and waits
  for ACKs before sending more.

The ACK bytes are mixed with the other bytes the main board sends (text,
frames): the PC filters them out.

### PC → main: commands

A command is one character, sometimes followed by a payload.

| Byte | Command | Payload | Main board answer |
|---|---|---|---|
| `'p'` | ping | none | `PONG\n\r` |
| `'e'` | echo mode | bytes, then `EOT` (0x04) | the bytes, back. The board stays in echo mode until reset. |
| `'m'` | media update | `api_media_update_t`, exactly 133 bytes | `media Mode activated\n\r`, then the state is shown |
| `'P'` | the robot's SD card: play / pause | none | the main board sends `PAUSE` to a playing bonus, `PLAY` otherwise, whatever source it shows |
| `'N'` | the robot's SD card: next | none | `NEXT` to the bonus |
| `'B'` | the robot's SD card: previous | none | `PREV` to the bonus |

Once a command has started, its payload must come without a gap of more
than **500 ms** (`PAYLOAD_TIMEOUT`), or the board drops it
(`ERROR:Command timeout`). An unknown command byte gives
`ERROR:Invalid command`; a command sent while the last one is not handled yet,
`ERROR:Command queue busy`.

`api_media_update_t` (133 bytes, no padding on AVR):

| Offset | Size | Field | |
|---|---|---|---|
| 0 | 64 | `title` | ASCII, NUL padded |
| 64 | 64 | `artist` | ASCII, NUL padded |
| 128 | 1 | `status` | 0 no media, 1 playing, 2 stopped / paused |
| 129 | 2 | `position` | seconds |
| 131 | 2 | `duration` | seconds |

> The field order differs from the bonus link's `bonus_music_state_t`
> (status first there). Both carry the same information.

### Main → PC

- **ACK** (0x06): one per byte read, see above.
- **Text lines**, ending with `\n\r`: logs (`DEBUG:...`, `ERROR:...`),
  `PONG`, the media state, and **the bonus board's console text** (relayed
  as is, see the bonus link's `FORWARD`).
- **Client commands**, framed `STX` (0x02) `type` `payload` `ETX` (0x03):
  sent when a button or the volume knob is used while the PC is the active
  media source.

| Type | Meaning | Payload |
|---|---|---|
| `'p'` | play / pause | none |
| `'n'` | next | none |
| `'b'` | previous | none |
| `'v'` | volume | 1 byte, 0..255 |
| `'l'` | the robot's own music | `api_media_update_t`, 133 bytes (the layout above): what the bonus board plays, sent with each of its `MUSIC_STATE` while it is the active source (about every second) |

The `'l'` payload is binary: an ACK (0x06), STX or ETX byte may appear inside
it. The PC reads the 133 bytes after the type as they are, never as text or
ACKs (`boards/main.py`, `_read_frame`). When no `'l'` frame has come for
3 s, the robot shows another source again (the PC).

---

## 2. Bonus link: main board ↔ bonus board

Main board USART1 (connector J10) to bonus board USART0 (connector J1),
250000 baud 8N1.

### Frame

```
SOF (0xA5) | type | len | payload[len]
```

- `len` is 0..140 (`BONUS_LINK_MAX_PAYLOAD`). The bonus accepts commands
  up to 64 bytes of payload (`LINK_COMMAND_MAX_PAYLOAD`), longer ones are
  dropped.
- No checksum (KISS: short wires, the boards are ours).
- Bytes outside a frame are skipped until the next `SOF`.

### Acknowledgement

- **Bonus → main frames are ACKed**: the main board answers each complete
  frame with one `ACK` byte (0x06), outside any frame. The bonus sends its
  next frame only after it, or gives up after **1 s** (`LINK_ACK_TIMEOUT`)
  and goes on with the next one.
- **Main → bonus commands are not ACKed**: the bonus answers with a
  `MUSIC_STATE`, which is enough to see the result.

### Bonus → main frames

| Type | Name | Payload | When |
|---|---|---|---|
| 0x01 | `FORWARD` | text | bonus console: the main relays the bytes to the PC as is |
| 0x02 | `SD_CARD_INSERTED` | none | a playable card appeared (at boot too) |
| 0x03 | `MUSIC_STATE` | `bonus_music_state_t`, 133 bytes | every change, and every second (position) |
| 0x04 | `SD_CARD_REMOVED` | none | the card is gone or unreadable |

A card event is always sent before the `MUSIC_STATE` that follows it.

`bonus_music_state_t` (133 bytes, packed):

| Offset | Size | Field | |
|---|---|---|---|
| 0 | 1 | `status` | 0 no media, 1 playing, 2 paused |
| 1 | 2 | `position` | seconds |
| 3 | 2 | `duration` | seconds |
| 5 | 64 | `title` | ASCII, NUL padded (`no SD card` when there is none) |
| 69 | 64 | `artist` | ASCII, NUL padded |

### Main → bonus frames

| Type | Name | Payload | Effect on the bonus |
|---|---|---|---|
| 0x81 | `FORWARD` | text | PC text for the bonus console (not used yet: ignored) |
| 0x82 | `PLAY` | none | resume |
| 0x83 | `PAUSE` | none | pause (silence, the card stream is closed) |
| 0x84 | `NEXT` | none | next track (after the last: the first) |
| 0x85 | `PREV` | none | previous track (before the first: the last) |
| 0x86 | `VOLUME` | 1 byte | 0 = mute, 1..255 = -60..0 dB (0.5 dB steps), under the speaker protections |

---

## 3. Flows

### Media source on the main board

The main board shows and controls one media source at a time: the **PC** or
the **bonus** (`firmware/main_pcb/srcs/services/media/media.c`).

- A source that says it **plays** becomes the active one.
- Until the PC has sent any media update, a bonus **with a card** is the
  source (it starts paused): the buttons reach it without a PC.
- The state of the source that is not active is ignored (the bonus sends
  its state every second: the screen would flip).
- When the source changes, it gets the current volume of the knob at once.

### Buttons and knob

```
button / knob ──> main media.c ──> active source?
                                     PC    : STX 'p'|'n'|'b'|'v' ... ETX   (UART API)
                                     bonus : PLAY|PAUSE / NEXT / PREV / VOLUME (bonus link)
```

The pause button sends `PAUSE` to a playing bonus, `PLAY` otherwise.

### Music state

```
PC:    'm' + api_media_update_t ──> main ──> screen
bonus: MUSIC_STATE ──ACK──> main ──> screen
```

### The robot's own music, on the PC

```
bonus: MUSIC_STATE ──ACK──> main (bonus active) ──STX 'l' api_media_update_t ETX──> PC
```

The PC shows it (`bernard main mpris --json`: a `robot` state; the desktop
app's Player page) and drives it (`'P'` `'N'` `'B'`: `sd playpause|next|prev`
on the command's stdin, the SD card's buttons in the app).

Whether one pauses the other is the PC's choice (`--one-at-a-time`, stdin
`one-at-a-time on|off`, off by default: a video on the PC and the robot's
music may well play together). On: the SD card starting pauses the PC's
player (MPRIS `Pause`), the PC's player starting pauses the SD card (`'P'`,
sent only while the robot says it plays).

### Bonus console text

```
bonus link_log() ──FORWARD──> main ──ACK, bytes as is──> PC
```

### Flashing and debugging the bonus

The bonus board has no USB of its own. To flash it or see its boot logs,
the main board runs a relay firmware for the time of it,
`firmware/tool/flasher` (see its README), driven by the PC companion:
`bernard flash bonus`, `bernard console bonus`.

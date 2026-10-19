# Flasher: the main board as a relay for the bonus board

The bonus board has no USB of its own: it sits on the main board's J10.
This small firmware, put on the main board for the time of it, relays the
bonus board's UART (and its bootloader) to the PC.

You normally never run it by hand: the PC companion does it.

```sh
cd software/pc_companion
uv run bernard flash bonus                  # flasher on the main, bonus flashed, main firmware back
uv run bernard flash bonus --keep-flasher   # same, the flasher stays (for the console)
uv run bernard console bonus                # bonus boot logs and commands, through it
uv run bernard flash main                   # the main firmware back
```

## By hand

```sh
make flash      # build it and put it on the main board (avrdude, /dev/ttyUSB0)
```

## How it works

Wiring: main USART1 (J10) ↔ bonus USART0; main PD4 → bonus ~RESET (through
470 Ω). PC on the main's USART0 (USB). 250000 baud on both sides; Urboot on
the bonus follows the rate (autobaud).

It prints `FLASHER READY`, then waits for one command byte from the PC:

| Byte | Action |
|---|---|
| `'f'` | resets the bonus into its bootloader (Urboot, 1 s window), answers `BONUS FLASH`, then forwards both UARTs until **1.5 s without a byte from the PC**, answers `BONUS FLASH done` and waits again |
| `'c'` | forwards both ways for good (console), until the main resets |

Things to know when driving it:

- Opening the USB port resets the main board (DTR): wait for `FLASHER READY`.
- After `'f'`, send nothing during the bootloader's window unless it is
  avrdude: any byte keeps Urboot from starting the bonus app.
- The console (`'c'`) does not reset the bonus: send `'f'` first to see
  the boot logs, then `'c'` once `BONUS FLASH done` comes.
- avrdude must not run on the real port (it toggles DTR, which resets the
  main): `bernard` runs it on a pseudo terminal and forwards the bytes, and
  sends `'f'` only on avrdude's first sync (the 1 s window is too short for
  avrdude's start-up).

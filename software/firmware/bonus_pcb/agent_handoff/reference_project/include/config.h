/*
 * config.h - board/pin configuration for the TAS5805M bare-metal library
 *            on ATmega1284P.
 *
 * Edit this file to match your wiring. All the driver code references
 * these symbols instead of hard-coded pins.
 */
#ifndef CONFIG_H
#define CONFIG_H

/* -------------------------------------------------------------------- */
/* CPU clock                                                            */
/* -------------------------------------------------------------------- */
/* Set this to match your crystal/resonator. It can also be passed on
 * the avr-gcc command line (-DF_CPU=...) from the Makefile; the
 * Makefile in this project does that, so this value is only the
 * fallback used when compiling a single file by hand. */
#ifndef F_CPU
#define F_CPU 16000000UL
#endif

/* -------------------------------------------------------------------- */
/* I2C / TWI (control port to the TAS5805M)                             */
/* -------------------------------------------------------------------- */
/* SDA/SCL are fixed to PC1/PC0 by the ATmega1284P hardware (TWI pins),
 * there is nothing to configure here for the pins themselves. */
#define I2C_SCL_HZ            100000UL   /* 100 kHz standard mode.  */

/* Default 7-bit I2C address of the TAS5805M. This depends on the
 * resistor wired to the ADR pin on your board (see README.md). The
 * firmware also runs a full bus scan at boot so you don't have to get
 * this exactly right for the "does my wiring work" test -- but
 * tas5805m_init() needs a concrete address to talk to, so set it here
 * once you know it (the scan will tell you).
 */
#ifndef TAS5805M_I2C_ADDR
#define TAS5805M_I2C_ADDR     0x2D
#endif

/* -------------------------------------------------------------------- */
/* Output stage wiring: BTL vs PBTL                                     */
/* -------------------------------------------------------------------- */
/* Set to 1 if your board's amplifier outputs are wired in PBTL (both
 * internal H-bridges paralleled into one higher-current mono output -
 * more power to a single speaker), 0 for normal two-channel BTL
 * wiring (each bridge drives its own speaker). This is a PHYSICAL
 * wiring fact about your board, not a preference - it must match how
 * OUT_A/OUT_B are actually connected, or the chip's internal signal
 * routing won't agree with what it's soldered to. See README.md's
 * PBTL notes (wiring diagram + minimum load impedance) before flipping
 * this on real hardware.
 *
 * Side effect worth knowing: per the datasheet, in PBTL mode the chip
 * only ever reads the LEFT slot of the I2S frame - the Right slot is
 * still shifted out (frame timing doesn't change) but its content is
 * ignored by the hardware. i2s_usart.c still duplicates the mono
 * sample into both slots regardless, which is harmless under PBTL and
 * is what makes both amplifier outputs carry the signal if you ever
 * switch this back to BTL.
 */
#define TAS_OUTPUT_PBTL 1

/* -------------------------------------------------------------------- */
/* TAS5805M control pins                                                */
/* -------------------------------------------------------------------- */
/* PDN (power-down / reset) pin: drive LOW to hold the chip in reset /
 * shutdown, HIGH to enable it. Required - the chip will NAK on I2C
 * while held in PDN. Pick any free GPIO. */
#define TAS_PDN_DDR   DDRB
#define TAS_PDN_PORT  PORTB
#define TAS_PDN_BIT   PB2

/* FAULT pin (optional): open-drain, active LOW output from the chip.
 * Wire it with a pull-up (many breakout boards already have one) and
 * read it as an input. Comment out TAS_HAVE_FAULT_PIN if you didn't
 * wire it -- everything else still works, you just lose live fault
 * detection. */
#define TAS_HAVE_FAULT_PIN
#define TAS_FAULT_DDR  DDRB
#define TAS_FAULT_PORT PORTB
#define TAS_FAULT_PIN  PINB
#define TAS_FAULT_BIT  PB3

/* -------------------------------------------------------------------- */
/* I2S-over-USART0 (audio data to the TAS5805M)                         */
/* -------------------------------------------------------------------- */
/* These three pins are NOT arbitrary: BCLK and SDATA are fixed by the
 * ATmega1284P silicon to USART0's XCK0/TXD0 pins because we drive them
 * with the USART hardware in Master SPI mode. Only WS is a plain GPIO
 * and can be moved.
 *
 *   BCLK  (bit clock)   -> PB0 (XCK0)  -> TAS5805M pin "SCLK"/"BCLK"
 *   SDATA (audio data)  -> PD1 (TXD0)  -> TAS5805M pin "SDIN"
 *   WS    (word select) -> PB1 (GPIO)  -> TAS5805M pin "LRCLK"/"WS"
 */
#define I2S_WS_DDR    DDRB
#define I2S_WS_PORT   PORTB
#define I2S_WS_BIT    PB1

/* Sample rate used by the test-tone generator in main.c. Keep this
 * modest (8-16 kHz) for the first bring-up: it gives the ISR a huge
 * timing margin and is plenty to prove the wiring / hear a tone.
 * TAS5805M supports 32/44.1/48/88.2/96 kHz per the datasheet, so once
 * this is working you can raise it for real playback (see README). */
#define I2S_SAMPLE_RATE_HZ   16000UL

/* -------------------------------------------------------------------- */
/* Debug console (USART1) - completely separate from the I2S USART0     */
/* -------------------------------------------------------------------- */
#define DEBUG_UART_BAUD  38400UL

#endif /* CONFIG_H */

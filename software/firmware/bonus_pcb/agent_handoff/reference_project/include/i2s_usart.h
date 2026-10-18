/*
 * i2s_usart.h - generates an I2S-like audio clock/data stream using
 * USART0 in Master SPI (MSPIM) mode.
 *
 * ATmega1284P has no dedicated I2S/audio peripheral. The standard
 * trick (used in a bunch of AVR audio projects) is to run a USART in
 * "Master SPI mode": the hardware shift register generates a
 * continuous bit clock on XCK0 and shifts data out on TXD0, exactly
 * like a free-running SPI master. We supply it a byte at a time from
 * the UDRE ("data register empty") interrupt, and toggle a plain GPIO
 * for word-select (WS/LRCLK) synchronised to the byte boundaries.
 *
 * Wire format produced: 16-bit, 2-channel, LEFT-JUSTIFIED (not
 * strict Philips I2S - no extra one-bit-clock delay between the WS
 * edge and the MSB). We configure the TAS5805M's SAP_CTRL1 register
 * to match (see tas5805m.c). Left-justified is simpler to generate
 * correctly from a byte-oriented shift register than true I2S,
 * because WS only ever changes on a byte boundary, which is also
 * exactly where the MSB of a word starts - no sub-bit timing tricks
 * needed.
 *
 * For this first "mono / prove the wiring" milestone, the SAME sample
 * is written into both the left and right slot every frame, so the
 * left/right (WS polarity) convention doesn't actually matter yet -
 * whichever channel the chip thinks is "left", it gets your mono
 * signal. That will matter once you move to real stereo playback.
 *
 * Pins used (see config.h to change WS; BCLK/SDATA are fixed by the
 * silicon to USART0's XCK0/TXD0):
 *   BCLK  = PB0 (XCK0)
 *   SDATA = PD1 (TXD0)
 *   WS    = PB1 (plain GPIO, see I2S_WS_* in config.h)
 */
#ifndef I2S_USART_H
#define I2S_USART_H

#include <stdint.h>

/* Signature of the function that supplies the next mono sample.
 * Called from inside the audio ISR (once per output frame), so it
 * must be fast and must not call anything that disables interrupts
 * for long or blocks. Return a signed 16-bit PCM sample. */
typedef int16_t (*i2s_sample_source_t)(void);

/* Configures USART0 for Master SPI mode at the bit clock rate needed
 * for `sample_rate_hz` (BCLK = 32 * fs: 16 bits x 2 channels), sets
 * up the WS pin, and registers the callback used to pull samples.
 * Does NOT start the clock yet - call i2s_start(). */
void i2s_init(uint32_t sample_rate_hz, i2s_sample_source_t source);

/* Enables the UDRE interrupt and starts shifting. From this point the
 * BCLK/WS/SDATA lines are continuously running - the TAS5805M's PLL
 * needs a stable, free-running BCLK, so once started you generally
 * want to keep it running rather than stop/restart repeatedly. */
void i2s_start(void);

/* Disables the UDRE interrupt, halting the clock. Mostly useful for
 * power-down / re-init sequences. */
void i2s_stop(void);

#endif /* I2S_USART_H */

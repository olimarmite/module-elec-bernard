#ifndef I2S_H
#define I2S_H

#include <stdint.h>

/* I2S to the TAS5805M (left justified, 16 bits, 2 slots, 32 SCLK per frame):
 *   - USART1 in master SPI mode: SCLK on XCK1 (PD4), SDIN on TXD1 (PD3)
 *   - Timer1 CTC toggling OC1A (PD5) every half frame: LRCLK
 * Both run from the CPU clock: LRCLK stays locked to SCLK, no jitter.
 * An interrupt (asm, ~39 cycles) sends the next byte of a 256-byte ring at
 * each byte: 4 per frame, ~40 % of the CPU.
 *
 * It must write UDR1 within ~96 cycles of its flag (one byte on the wire):
 * later, SCLK stops a moment while LRCLK goes on, and the data stay shifted
 * by whole bits against LRCLK until the next i2s_start() (white noise over
 * the music). So any other interrupt or cli() must keep interrupts off for
 * at most ~60 cycles (the USART0 RX interrupt reads UDR0 and sets them on
 * again first, see uart.c).
 *
 * SCLK = F_CPU / (2 * (UBRR + 1)), fs = F_CPU / (64 * (UBRR + 1)).
 * UBRR 5 at 16 MHz: fs = 41 667 Hz, the only rate the TAS auto detection
 * takes (it sees the 48 kHz class). */

#define I2S_UBRR 5
#define I2S_SAMPLE_RATE (F_CPU / (64UL * (I2S_UBRR + 1)))
#define I2S_BIT_CYCLES (2 * (I2S_UBRR + 1))          // CPU cycles per SCLK period
#define I2S_HALF_FRAME_CYCLES (16 * I2S_BIT_CYCLES)  // one slot: LRCLK half period

/* LRCLK must change on the first bit (MSB) of each sample (left justified),
 * within half a bit (+-6 cycles). The USART and Timer1 never drift, but the
 * offset between them after i2s_start() is set by the hardware: Timer1
 * starts with TCNT1 = I2S_LRCLK_OFFSET (0..191), i.e. its edges that many
 * cycles earlier. Measured with I2S_PROBE (see i2s_probe_measure).
 *
 * 2026-10-18, offset 0: "LRCLK early by 3 cycles" on 24 starts out of 24
 * (3-cycle steps: really 0..6 early). Made 3 cycles later to be centred:
 * 192 - 3 = 189, left within +-3 cycles (a quarter of a bit). */
#define I2S_LRCLK_OFFSET 189

#ifdef I2S_PROBE
/* Software logic analyser, kept for the day the start-up changes: PIND every
 * 3 cycles around a frame start, with left = 0x8000 / right = 0 in the ring
 * (one rising SDIN edge per frame, on the MSB). Returns the LRCLK edge minus
 * the MSB start in cycles (> 0: LRCLK late, add it to I2S_LRCLK_OFFSET), or
 * I2S_PROBE_NOT_FOUND. Interrupts off for ~150 cycles: more than the
 * margin above, the measure itself can make the data slip. One measure per
 * i2s_start() is reliable, the next ones are not. */
#define I2S_PROBE_NOT_FOUND 0x7FFF
int16_t i2s_probe_measure(void);
#endif

void i2s_init(void);   // pins, ring filled with silence
void i2s_start(void);  // clocks on, the interrupt sends the ring
void i2s_stop(void);

uint8_t i2s_free_frames(void); // frames that can be written now
void i2s_write_frame(int16_t left, int16_t right); // only if i2s_free_frames()
uint8_t i2s_take_underrun(void); // 1 if the ring ran empty since the last call

#endif

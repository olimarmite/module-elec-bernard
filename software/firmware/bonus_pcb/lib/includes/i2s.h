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
 * SCLK = F_CPU / (2 * (UBRR + 1)), fs = F_CPU / (64 * (UBRR + 1)).
 * UBRR 5 at 16 MHz: fs = 41 667 Hz, the only rate the TAS auto detection
 * takes (it sees the 48 kHz class). */

#define I2S_UBRR 5
#define I2S_SAMPLE_RATE (F_CPU / (64UL * (I2S_UBRR + 1)))
#define I2S_BIT_CYCLES (2 * (I2S_UBRR + 1))          // CPU cycles per SCLK period
#define I2S_HALF_FRAME_CYCLES (16 * I2S_BIT_CYCLES)  // one slot: LRCLK half period

void i2s_init(void);   // pins, ring filled with silence
void i2s_start(void);  // clocks on, the interrupt sends the ring
void i2s_stop(void);

uint8_t i2s_free_frames(void); // frames that can be written now
void i2s_write_frame(int16_t left, int16_t right); // only if i2s_free_frames()
uint8_t i2s_take_underrun(void); // 1 if the ring ran empty since the last call

#endif

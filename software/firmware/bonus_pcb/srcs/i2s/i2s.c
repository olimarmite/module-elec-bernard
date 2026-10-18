#include "i2s.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"

/* Ring of already serialized bytes: L_hi, L_lo, R_hi, R_lo, ...
 * Page aligned so the ISR builds the address with a single ldi and the
 * 8-bit index wraps for free. Index % 4 == 0 is always L_hi.
 *   i2s_rd: next byte the ISR loads into UDR1 (ISR only)
 *   i2s_wr: next byte the producer writes, multiple of 4 (main loop only) */
uint8_t i2s_ring[256] __attribute__((aligned(256)));
volatile uint8_t i2s_rd;
volatile uint8_t i2s_wr;
volatile uint8_t i2s_underrun; // sticky, set non-zero by the ISR

/* UDRE fires when UDR1 has just moved to the shift register: the byte
 * queued now goes out after the one that just started (96 cycles at
 * UBRR 5, 112 at UBRR 6). Hand written to stay short: only flag-free
 * instructions (lds/sts/ld/ldi/cpse/rjmp), so SREG is never touched and
 * only r0, r30, r31 are saved.
 * Cycles (normal path): 4..5 response + 3 jmp + 6 push + 14 body + 6 pop
 * + 5 reti = ~39 per byte. Verify with: make disasm.
 * Underrun (ring empty): still advance, so index % 4 stays in phase with
 * LRCLK. Stale bytes go out for one lap, then the producer catches up. */
ISR(USART1_UDRE_vect, ISR_NAKED) {
  __asm__ __volatile__(
    "push r30                 \n\t"
    "push r31                 \n\t"
    "push r0                  \n\t"
    "lds  r30, %[rd]          \n\t"
    "lds  r31, %[wr]          \n\t"
    "cpse r30, r31            \n\t" // rd == wr -> ring empty
    "rjmp 1f                  \n\t"
    "ldi  r31, hi8(%[ring])   \n\t"
    "sts  %[ur], r31          \n\t" // flag = ring page, never 0
    "1:                       \n\t"
    "ldi  r31, hi8(%[ring])   \n\t"
    "ld   r0, Z+              \n\t" // Z+ keeps SREG intact, r30 = rd + 1
    "sts  %[udr], r0          \n\t"
    "sts  %[rd], r30          \n\t"
    "pop  r0                  \n\t"
    "pop  r31                 \n\t"
    "pop  r30                 \n\t"
    "reti                     \n\t"
    :
    : [rd] "i"(&i2s_rd),
      [wr] "i"(&i2s_wr),
      [ur] "i"(&i2s_underrun),
      [ring] "i"(i2s_ring),
      [udr] "n"(_SFR_MEM_ADDR(UDR1)));
}

void i2s_init(void) {
  DDRD |= _BV(I2S_SDIN_BIT) | _BV(I2S_SCLK_BIT) | _BV(I2S_LRCLK_BIT);
  PORTD &= (uint8_t)~(_BV(I2S_SDIN_BIT) | _BV(I2S_SCLK_BIT) | _BV(I2S_LRCLK_BIT));
  i2s_fill(0, 0);
}

void i2s_start(void) {
  // Timer1 stopped, CTC (TOP = OCR1A), toggle OC1A on match
  TCCR1B = 0;
  TCCR1A = _BV(COM1A0);
  OCR1A = I2S_HALF_FRAME_CYCLES - 1;
  TCNT1 = 0;
  if (I2S_PORT_PIN & _BV(I2S_LRCLK_BIT)) {
    TCCR1C = _BV(FOC1A); // start with LRCLK low
  }

  // MSPIM init order from the datasheet: UBRR = 0, XCK output, mode, TX enable, then baud
  UBRR1 = 0;
  UCSR1C = _BV(UMSEL11) | _BV(UMSEL10); // MSPIM, MSB first, UCPOL = UCPHA = 0
  UCSR1B = _BV(TXEN1);                  // data changes on falling SCLK, chip samples on rising

  uint8_t sreg = SREG;
  cli();
  i2s_rd = 1;
  UBRR1 = I2S_UBRR;                      // also restarts the baud generator
  UDR1 = i2s_ring[0];                    // empty pipeline: goes straight to the shift register
  TCCR1B = _BV(WGM12) | _BV(CS10);      // LRCLK starts, prescaler 1
  UCSR1B = _BV(TXEN1) | _BV(UDRIE1);
  SREG = sreg;
  // Fixed LRCLK/SCLK phase now, aligned afterwards by i2s_probe_calibrate()
}

void i2s_stop(void) {
  UCSR1B = 0; // TX finishes the bytes already queued, then stops
  TCCR1B = 0;
}

// Overwrite the whole ring with one frame (silence, probe pattern)
void i2s_fill(int16_t left, int16_t right) {
  for (uint16_t i = 0; i < 256; i += 4) {
    i2s_ring[i] = (uint8_t)((uint16_t)left >> 8);
    i2s_ring[i + 1] = (uint8_t)left;
    i2s_ring[i + 2] = (uint8_t)((uint16_t)right >> 8);
    i2s_ring[i + 3] = (uint8_t)right;
  }
}

uint8_t i2s_free_frames(void) {
  return (uint8_t)((uint8_t)(i2s_rd - i2s_wr - 1) >> 2);
}

void i2s_write_frame(int16_t left, int16_t right) {
  uint8_t i = i2s_wr;

  i2s_ring[i] = (uint8_t)((uint16_t)left >> 8);
  i2s_ring[(uint8_t)(i + 1)] = (uint8_t)left;
  i2s_ring[(uint8_t)(i + 2)] = (uint8_t)((uint16_t)right >> 8);
  i2s_ring[(uint8_t)(i + 3)] = (uint8_t)right;
  i2s_wr = (uint8_t)(i + 4); // publish after the data (single byte store, atomic)
}

/* Bulk path for the SD player: `frames` mono s16le samples from a byte
 * ring of mask+1 bytes (power of 2, *pos even) into L and R. The caller
 * checked the space on both sides. ~20 cycles per frame instead of ~100
 * through next_sample() + i2s_write_frame(). */
void i2s_write_mono_le(const uint8_t *src, uint16_t *pos, uint16_t mask, uint8_t frames) {
  uint8_t w = i2s_wr;
  uint16_t p = *pos;

  while (frames--) {
    uint8_t lo = src[p];
    uint8_t hi = src[p + 1]; // p even: never wraps between the two bytes
    p = (p + 2) & mask;
    i2s_ring[w] = hi;
    i2s_ring[(uint8_t)(w + 1)] = lo;
    i2s_ring[(uint8_t)(w + 2)] = hi;
    i2s_ring[(uint8_t)(w + 3)] = lo;
    w = (uint8_t)(w + 4);
    i2s_wr = w; // publish each frame
  }
  *pos = p;
}

/* After the ring idled (boot, long blocking work), the ISR may sit just
 * behind i2s_wr and catch it once. Restart the producer a few bytes
 * ahead of the ISR, on a frame boundary (5..8 bytes = 2+ byte times). */
void i2s_resync(void) {
  i2s_wr = (uint8_t)((i2s_rd + 8) & 0xFC);
  i2s_underrun = 0;
}

uint8_t i2s_take_underrun(void) {
  uint8_t flag = i2s_underrun;
  i2s_underrun = 0;
  return flag != 0;
}

/* Move every LRCLK edge `cycles` CPU cycles earlier (negative = later)
 * without stopping anything. Half frames are removed by forcing an OC1A
 * toggle (inverting a square wave = shifting it by half a period), the
 * rest by adding to TCNT1 while it runs. `write_latency` is the number of
 * cycles between the TCNT1 read and write in the asm below. */
void i2s_shift_lrclk(int16_t cycles, int16_t write_latency) {
  const int16_t half = I2S_HALF_FRAME_CYCLES;
  uint8_t flip = 0;

  while (cycles >= half / 2) {
    cycles -= half;
    flip ^= 1;
  }
  while (cycles < -half / 2) {
    cycles += half;
    flip ^= 1;
  }
  if (flip) {
    TCCR1C = _BV(FOC1A);
  }

  int16_t delta = cycles + write_latency;
  // Safe counter window: no compare match while we read/modify/write,
  // and the new value stays below TOP (-40 cycles margin for the C check)
  int16_t lo = delta < 0 ? -delta : 0;
  int16_t hi = (delta > 0 ? half - 3 - delta : half - 3) - 40;
  uint16_t sum;

  for (;;) {
    cli();
    int16_t t = (int16_t)TCNT1;
    if (t >= lo && t <= hi) {
      __asm__ __volatile__(
        "lds  %A0, %[tl]   \n\t" // low byte first latches the high byte
        "lds  %B0, %[th]   \n\t"
        "add  %A0, %A1     \n\t"
        "adc  %B0, %B1     \n\t"
        "sts  %[th], %B0   \n\t" // high byte first, low byte commits
        "sts  %[tl], %A0   \n\t"
        : "=&r"(sum)
        : "r"(delta),
          [tl] "n"(_SFR_MEM_ADDR(TCNT1L)),
          [th] "n"(_SFR_MEM_ADDR(TCNT1H)));
      sei();
      return;
    }
    sei();
  }
}

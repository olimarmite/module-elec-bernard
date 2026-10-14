#include "i2s_probe.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"
#include "i2s.h"
#include "uart.h"

#define SAMPLE_CYCLES 3   // in + st X+
#define FIRST_SAMPLE  3   // cycles from the TCNT1L read to sample 0
#define CALIB_ROUNDS  10
#define CALIB_AVERAGE 8

static uint8_t samples[I2S_PROBE_SAMPLES];
static uint16_t sample_tcnt; // TCNT1 read right before sample 0
static int8_t sdin_rise;     // index of the left slot MSB, -1 if none

/* Waits until the ISR has just queued ring[0] (= L_hi, the frame start),
 * so ring[255] is on the wire and the frame boundary is ~45 cycles after
 * the capture starts. Interrupts are off for ~100 cycles only: UDR1 is
 * already loaded, so the next UDRE deadline is one byte time away. */
static void capture(void) {
  uint8_t *ptr = samples;
  uint16_t t;

  while (i2s_rd == 1) {
  }
  while (i2s_rd != 1) {
  }
  uint8_t sreg = SREG;
  cli();
  __asm__ __volatile__(
    "lds  %A0, %[tl]            \n\t"
    "lds  %B0, %[th]            \n\t"
    ".rept %[n]                 \n\t"
    "in   __tmp_reg__, %[pin]   \n\t"
    "st   X+, __tmp_reg__       \n\t"
    ".endr                      \n\t"
    : "=&r"(t), "+x"(ptr)
    : [tl] "n"(_SFR_MEM_ADDR(TCNT1L)),
      [th] "n"(_SFR_MEM_ADDR(TCNT1H)),
      [pin] "I"(_SFR_IO_ADDR(I2S_PORT_PIN)),
      [n] "n"(I2S_PROBE_SAMPLES)
    : "memory");
  SREG = sreg;
  sample_tcnt = t;
}

static uint8_t level(uint8_t i, uint8_t bit) {
  return (samples[i] >> bit) & 1;
}

static int8_t find_rise(uint8_t bit) {
  for (uint8_t i = 1; i < I2S_PROBE_SAMPLES; i++) {
    if (!level(i - 1, bit) && level(i, bit)) {
      return (int8_t)i;
    }
  }
  return -1;
}

static int8_t find_edge(uint8_t bit) {
  for (uint8_t i = 1; i < I2S_PROBE_SAMPLES; i++) {
    if (level(i - 1, bit) != level(i, bit)) {
      return (int8_t)i;
    }
  }
  return -1;
}

// Wrap into [-half, half) of a 2 * half period
static int16_t wrap_frame(int16_t v) {
  const int16_t half = I2S_HALF_FRAME_CYCLES;
  while (v >= half) {
    v -= 2 * half;
  }
  while (v < -half) {
    v += 2 * half;
  }
  return v;
}

/* Time (cycles from sample 0) of an LRCLK rising edge. Taken from the
 * capture when an edge is visible, else predicted from TCNT1 and the
 * LRCLK level (+-2 cycles, good enough for the coarse first step). */
static int16_t lrclk_rise_time(void) {
  const int16_t half = I2S_HALF_FRAME_CYCLES;
  int8_t edge = find_edge(I2S_LRCLK_BIT);

  if (edge > 0) {
    int16_t t = (int16_t)edge * SAMPLE_CYCLES;
    return level((uint8_t)edge, I2S_LRCLK_BIT) ? t : t + half;
  }
  int16_t next_toggle = half - (int16_t)sample_tcnt - FIRST_SAMPLE;
  if (next_toggle <= 0) {
    next_toggle += half;
  }
  return level(0, I2S_LRCLK_BIT) ? next_toggle + half : next_toggle;
}

/* LRCLK rising edge minus left slot MSB start, in CPU cycles.
 * 0 = left-justified alignment, > 0 = LRCLK late. Needs the probe
 * pattern (L = 0x8000, R = 0) in the ring: SDIN has one rising edge
 * per frame, exactly at the left MSB. */
int16_t i2s_probe_measure(void) {
  capture();
  sdin_rise = find_rise(I2S_SDIN_BIT);
  if (sdin_rise < 0) {
    return I2S_PROBE_ERROR_NO_DATA;
  }
  return wrap_frame(lrclk_rise_time() - (int16_t)sdin_rise * SAMPLE_CYCLES);
}

static int16_t abs16(int16_t v) {
  return v < 0 ? -v : v;
}

/* Edges are quantized to 3 cycles, the sampling phase moves between
 * captures, so the mean of several captures gets close to 1 cycle. */
static int16_t measure_average(void) {
  int16_t sum = 0;

  for (uint8_t i = 0; i < CALIB_AVERAGE; i++) {
    int16_t e = i2s_probe_measure();
    if (e == I2S_PROBE_ERROR_NO_DATA) {
      return e;
    }
    if (abs16(e) > 3 * SAMPLE_CYCLES) {
      return e; // coarse: one capture is enough
    }
    sum += e;
  }
  return (int16_t)((sum + (sum < 0 ? -CALIB_AVERAGE / 2 : CALIB_AVERAGE / 2)) / CALIB_AVERAGE);
}

/* Aligns LRCLK edges on the MSB of each slot (left-justified). The
 * write latency of the TCNT1 adjust is learned from the residual error,
 * so the loop converges even if the cycle estimate is off by a few.
 * Plays the probe pattern: call it before the amp goes to Play.
 * Returns the remaining error in cycles (or I2S_PROBE_ERROR_NO_DATA). */
int16_t i2s_probe_calibrate(void) {
  int16_t latency = 9;
  uint8_t adjusted = 0;
  int16_t e = 0;

  i2s_fill((int16_t)0x8000, 0);
  for (uint8_t round = 0; round < CALIB_ROUNDS; round++) {
    e = measure_average();
    if (e == I2S_PROBE_ERROR_NO_DATA || abs16(e) <= I2S_PROBE_TOLERANCE) {
      break;
    }
    if (adjusted && abs16(e) < 16) {
      latency += e; // residual after a shift = latency estimate error
    }
    i2s_shift_lrclk(e, latency);
    adjusted = 1;
  }
  return e;
}

static void print_row(const char *name, uint8_t bit) {
  uart_print(name);
  for (uint8_t i = 0; i < I2S_PROBE_SAMPLES; i++) {
    uart_putc(level(i, bit) ? '#' : '_');
  }
  uart_print_P(PSTR("\r\n"));
}

// Last capture, one column = 3 CPU cycles, '^' = detected left MSB
void i2s_probe_print(void) {
  print_row("  SCLK  ", I2S_SCLK_BIT);
  print_row("  LRCLK ", I2S_LRCLK_BIT);
  print_row("  SDIN  ", I2S_SDIN_BIT);
  uart_print_P(PSTR("        "));
  for (int8_t i = 0; i < I2S_PROBE_SAMPLES; i++) {
    uart_putc(i == sdin_rise ? '^' : ' ');
  }
  uart_print_P(PSTR("\r\n"));
}

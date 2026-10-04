/* Virtual bench for the bonus_pcb firmware (simavr 1.7).
 *
 * Runs the real ELF on a simulated ATmega1284P @ 16MHz with:
 *   - a fake TAS5805M on TWI (0x2C), NACKs while PDN (PC2) is low,
 *     models the book/page register file, RESET_CTRL, POWER_STATE
 *   - USART0 console printed on stdout
 *   - USART1 bytes (what the ISR feeds to the I2S shifter) recorded
 *   - LRCLK (OC1A, PD5) edges timed
 * Then checks the init order and the final register state.
 *
 * NOT simulated: simavr has no USART Master SPI mode, so there is no
 * SCLK/SDIN waveform and the byte rate follows simavr's async UART
 * timing (much slower than real). The probe calibration therefore
 * reports "no SDIN activity" here; it is covered by sim/probe_model.py. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "avr_ioport.h"
#include "avr_timer.h"
#include "avr_twi.h"
#include "avr_uart.h"
#include "sim_avr.h"
#include "sim_cycle_timers.h"
#include "sim_io.h"
#include "sim_elf.h"

#define F_CPU 16000000UL
#define TAS_ADDR 0x2C
#define MS(c) ((double)(c) * 1000.0 / F_CPU)

static avr_t *avr;
static int failures;

static void check(int ok, const char *what) {
  printf("  [%s] %s\n", ok ? " OK " : "FAIL", what);
  if (!ok) failures++;
}

/* ---------- PDN (PC2) ---------- */
static int pdn_level, pdn_pulses, awaiting_ack;
static avr_cycle_count_t pdn_low_at, pdn_high_at, pdn_low_len, pdn_low_min = ~0ULL, ack_gap_min = ~0ULL;

static void pdn_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  if (value && !pdn_level) {
    pdn_high_at = avr->cycle;
    pdn_low_len = avr->cycle - pdn_low_at;
    if (pdn_low_len < pdn_low_min) pdn_low_min = pdn_low_len;
    pdn_pulses++;
    awaiting_ack = 1;
  } else if (!value && pdn_level) {
    pdn_low_at = avr->cycle;
  }
  pdn_level = value ? 1 : 0;
}

/* ---------- PVDD (fake supply, cut on request) ---------- */
static int pvdd = 1;
static avr_cycle_count_t pvdd_cut_at, pvdd_back_at;

static void tas_reset(void);

static avr_cycle_count_t pvdd_off(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)when; (void)param;
  pvdd = 0;
  tas_reset(); // the chip loses its registers without PVDD
  return 0;
}

static avr_cycle_count_t pvdd_on(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)when; (void)param;
  pvdd = 1;
  return 0;
}

/* ---------- injected output fault (DC on the speaker, latched) ---------- */
static int fault_test, fault_on;
static unsigned long fault_clears_after;
static avr_cycle_count_t fault_at;

static avr_cycle_count_t inject_fault(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)when; (void)param;
  fault_on = 1; // CHAN_FAULT = left DC, chip drops to HiZ until FAULT_CLEAR
  return 0;
}

/* ---------- LRCLK (PD5) ---------- */
/* simavr runs timer events at instruction boundaries, so single edges
 * jitter by a few cycles in the sim: check the average over all edges. */
static unsigned long lrclk_edges;
static int lrclk_level = -1;
static avr_cycle_count_t lrclk_first, lrclk_last;

static void lrclk_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  if ((int)!!value == lrclk_level) return; // not an edge
  lrclk_level = !!value;
  if (!lrclk_edges) lrclk_first = avr->cycle;
  lrclk_last = avr->cycle;
  lrclk_edges++;
}

/* ---------- PC side of the UART stream (tools/stream.py model) ---------- */
#define STREAM_SAMPLES 12000
static int stream_test, stream_ulaw;
static long stream_bytes; // bytes the PC has to send
static uint8_t flow[7];
static int flow_len = -1;          // -1: not inside a flow message
static long flow_free = -1, flow_recv, flow_base = -1;
static long stream_sent;
static avr_irq_t *uart0_in;

// Independent mu-law decoder (ITU G.711), to check the board's table
static int16_t ulaw_decode(uint8_t u) {
  u = (uint8_t)~u;
  int exponent = (u >> 4) & 7, mantissa = u & 0x0F;
  int v = (((mantissa << 3) + 0x84) << exponent) - 0x84;
  return (int16_t)((u & 0x80) ? -v : v);
}

static uint8_t ulaw_pattern(long i) {
  return (uint8_t)(0x80 | ((i * 37 + 5) % 127)); // never 0xFF/0x7F (= 0): easy to tell from silence
}

// What the speaker should get for sample i
static int16_t stream_pattern(long i) {
  return stream_ulaw ? ulaw_decode(ulaw_pattern(i)) : (int16_t)(i * 7 + 1); // never 0
}

/* mu-law stream carries 2 volume commands: 0x7F 0x50 (-16dB) at byte 4000,
 * 0x7F 0x10 (+16dB, above any cap) at byte 8000 */
#define CMD_BYTES 4
static uint8_t stream_byte(long n) {
  if (stream_ulaw) {
    if (n == 4000 || n == 8000) return 0x7F;
    if (n == 4001) return 0x50;
    if (n == 8001) return 0x10;
    return ulaw_pattern(n - (n > 8001 ? 4 : n > 4001 ? 2 : 0));
  }
  int16_t v = stream_pattern(n / 2);
  return (n & 1) ? (uint8_t)((uint16_t)v >> 8) : (uint8_t)v;
}

static avr_cycle_count_t stream_feed(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)param;
  if (flow_free >= 0 && stream_sent < stream_bytes) {
    long in_flight = stream_sent - (flow_recv - flow_base);
    if (in_flight < flow_free) {
      avr_raise_irq(uart0_in, stream_byte(stream_sent));
      stream_sent++;
    }
  }
  // simavr counts 11 bits/byte (always a parity bit): 176 cycles at 1Mbaud, 352 at 500k
  return when + (stream_ulaw ? 360 : 180);
}

/* ---------- consoles ---------- */
static char line[128];
static size_t line_len;
static int underrun_lines, saw_lost, saw_reinit_ok, saw_speaker_fault, saw_vol_msg;

static void uart0_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  if (flow_len >= 0 || value == 0x02) { // flow message: 0x02 free16 recv32
    if (flow_len < 0) flow_len = 0;
    flow[flow_len++] = (uint8_t)value;
    if (flow_len == 7) {
      flow_free = flow[1] | (flow[2] << 8);
      flow_recv = (long)(flow[3] | (flow[4] << 8) | ((uint32_t)flow[5] << 16) | ((uint32_t)flow[6] << 24));
      if (flow_base < 0) flow_base = flow_recv;
      flow_len = -1;
    }
    return;
  }
  putchar((int)value);
  if (value == '\n' || line_len == sizeof(line) - 1) {
    line[line_len] = 0;
    if (strstr(line, "underruns=") && !strstr(line, "underruns=00")) underrun_lines++;
    if (strstr(line, "amp lost")) saw_lost = 1;
    if (strstr(line, "re-init -> 0x00")) saw_reinit_ok = 1;
    if (strstr(line, "SPEAKER FAULT chan=0x08")) saw_speaker_fault = 1;
    if (strstr(line, "volume -16.0dB")) saw_vol_msg = 1;
    line_len = 0;
  } else {
    line[line_len++] = (char)value;
  }
  fflush(stdout);
}

static uint8_t i2s_bytes[1 << 20];
static size_t i2s_count;

static void uart1_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  if (i2s_count < sizeof(i2s_bytes)) i2s_bytes[i2s_count++] = (uint8_t)value;
}

/* ---------- fake TAS5805M ---------- */
static uint8_t page0[256], page1[256], book, page;
static uint8_t eq_page[256]; // book 0xAA page 0x24: EQ biquads BQ1..
static uint8_t vol_log[16];
static int vol_writes;
static char events[64]; // 'V' = DIG_VOL write, 'B' = loudness biquad (BQ4) fully written
static int n_events;
static int eq_writes;
static int selected, reg_ptr_set;
static uint8_t reg_ptr;
static unsigned long writes, nacks, resets;
static avr_cycle_count_t first_i2c_ack;
static unsigned long lrclk_edges_at_first_hiz;
static int hiz_seen;
static avr_irq_t *tas_irq;

static void tas_reset(void) {
  memset(page0, 0, sizeof(page0));
  page0[0x03] = 0x10; // DEVICE_CTRL_2: deep sleep, DSP in reset
  page0[0x33] = 0x02; // SAP_CTRL1: I2S 24-bit
  page0[0x35] = 0x11;
  page0[0x4C] = 0x30; // 0dB
  page0[0x75] = 0xF8;
}

static uint8_t *cur_page(void) {
  return page == 1 ? page1 : page0;
}

static void tas_write(uint8_t reg, uint8_t val) {
  writes++;
  if (reg == 0x00) { page = val; return; }
  if (reg == 0x7F) { book = val; return; }
  if (book == 0xAA && page == 0x24) {
    eq_page[reg] = val;
    eq_writes++;
    if (reg == 0x67 && n_events < 63) events[n_events++] = 'B'; // last byte of BQ4 (0x54..0x67)
    return;
  }
  if (book != 0) return;
  if (page == 0 && reg == 0x01) {
    if (val & 0x01) { tas_reset(); resets++; }
    return; // self clearing
  }
  if (page == 0 && reg == 0x03 && (val & 0x03) == 0x02 && !hiz_seen) {
    hiz_seen = 1;
    lrclk_edges_at_first_hiz = lrclk_edges;
  }
  if (page == 0 && reg == 0x4C && vol_writes < 16) vol_log[vol_writes++] = val;
  if (page == 0 && reg == 0x4C && n_events < 63) events[n_events++] = 'V';
  if (page == 0 && reg == 0x78) { // FAULT_CLEAR
    if (fault_on) fault_clears_after++;
    return;
  }
  cur_page()[reg] = val;
}

static uint8_t tas_read(uint8_t reg) {
  if (reg == 0x00) return page;
  if (reg == 0x7F) return book;
  if (page == 0) {
    switch (reg) {
    case 0x67: return 0x00;                  // DIE_ID (real value unknown)
    case 0x68: return fault_on ? 0x02 : (page0[0x03] & 0x03); // POWER_STATE: HiZ on fault
    case 0x39: return lrclk_edges ? 0x08 : 0x04; // PLL locked / BCK missing
    case 0x37: case 0x38: return 0x00;       // not modelled (no SCLK in sim)
    case 0x70: return fault_on ? 0x08 : 0x00; // CH1_DC_1
    case 0x71: case 0x72: case 0x73: return 0x00;
    }
  }
  return cur_page()[reg];
}

static void ack(uint8_t addr) {
  avr_raise_irq(tas_irq + TWI_IRQ_INPUT, avr_twi_irq_msg(TWI_COND_ACK, addr, 1));
}

/* simavr 1.7 bug: the megax4 core marks the TWI vector raise_sticky, so
 * writing 1 to TWINT does not clear it (real hardware does). The firmware
 * then sees TWINT at once and reads a stale TWSR. Undo that flag. */
static void fix_twint_sticky(void) {
  for (avr_io_t *io = avr->io_port; io; io = io->next) {
    if (io->kind && !strcmp(io->kind, "twi")) {
      ((avr_twi_t *)io)->twi.raise_sticky = 0;
    }
  }
}

static void tas_twi_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  avr_twi_msg_irq_t v;
  v.u.v = value;

  if (v.u.twi.msg & TWI_COND_STOP) selected = 0;
  if (v.u.twi.msg & TWI_COND_START) {
    selected = 0;
    if ((v.u.twi.addr >> 1) == TAS_ADDR) {
      if (!pdn_level || !pvdd) { nacks++; return; } // shutdown or no PVDD: no ACK
      selected = v.u.twi.addr;
      if (!first_i2c_ack) first_i2c_ack = avr->cycle;
      if (awaiting_ack) {
        if (avr->cycle - pdn_high_at < ack_gap_min) ack_gap_min = avr->cycle - pdn_high_at;
        awaiting_ack = 0;
      }
      if (!(selected & 1)) reg_ptr_set = 0; // write: next byte is the register
      ack((uint8_t)selected);
    }
  }
  if (!selected) return;
  if (v.u.twi.msg & TWI_COND_WRITE) {
    ack((uint8_t)selected);
    if (!reg_ptr_set) { reg_ptr = v.u.twi.data; reg_ptr_set = 1; }
    else tas_write(reg_ptr++, v.u.twi.data);
  }
  if (v.u.twi.msg & TWI_COND_READ) {
    avr_raise_irq(tas_irq + TWI_IRQ_INPUT,
                  avr_twi_irq_msg(TWI_COND_READ, (uint8_t)selected, tas_read(reg_ptr++)));
  }
}

/* ---------- DSP high-pass written by the firmware ---------- */
static double q527(int addr) {
  int32_t v = (int32_t)((uint32_t)eq_page[addr] << 24 | (uint32_t)eq_page[addr + 1] << 16 |
                        (uint32_t)eq_page[addr + 2] << 8 | eq_page[addr + 3]);
  return v / 134217728.0;
}

// |H(f)| in dB of biquads first..last-1 as stored by the chip (b0 b1 b2 -a1 -a2)
static double bq_gain_db(int first, int last, double f, double fs) {
  double w = 2 * M_PI * f / fs, mag = 1;
  for (int k = first; k < last; k++) {
    int a = 0x18 + k * 20;
    double b0 = q527(a), b1 = q527(a + 4), b2 = q527(a + 8), a1 = -q527(a + 12), a2 = -q527(a + 16);
    double nr = b0 + b1 * cos(w) + b2 * cos(2 * w), ni = -(b1 * sin(w) + b2 * sin(2 * w));
    double dr = 1 + a1 * cos(w) + a2 * cos(2 * w), di = -(a1 * sin(w) + a2 * sin(2 * w));
    mag *= sqrt((nr * nr + ni * ni) / (dr * dr + di * di));
  }
  return 20 * log10(mag);
}

static double eq_gain_db(double f, double fs) { return bq_gain_db(0, 3, f, fs); } // speaker filters
static double loudness_db(double f) { return bq_gain_db(3, 4, f, F_CPU / 384.0); } // BQ4

static void check_lowpass(double lpf) {
  const double fs = F_CPU / 384.0;
  if (lpf <= 0) {
    check(fabs(eq_gain_db(15000, fs)) < 0.05, "no low-pass: flat up to 15kHz");
    return;
  }
  printf("  low-pass %.0fHz: 1kHz %.2fdB, 10kHz %.2fdB, %.0fHz %.2fdB\n", lpf, eq_gain_db(1000, fs),
         eq_gain_db(10000, fs), lpf, eq_gain_db(lpf, fs));
  check(fabs(eq_gain_db(lpf, fs) + 3.01) < 0.2, "low-pass -3dB at its cutoff");
  check(fabs(eq_gain_db(1000, fs)) < 0.1, "low-pass flat at 1kHz");
}

static void check_highpass(double hpf, int order) {
  const double fs = F_CPU / 384.0; // UBRR 5
  if (hpf <= 0) {
    printf("  DSP EQ bytes written: %d, flat: 20Hz %.2fdB, 100Hz %.2fdB, 10kHz %.2fdB\n", eq_writes,
           eq_gain_db(20, fs), eq_gain_db(100, fs), eq_gain_db(10000, fs));
    check(eq_writes == 80, "4 biquads written (high-pass off)");
    check(fabs(eq_gain_db(20, fs)) < 0.01 && fabs(eq_gain_db(1000, fs)) < 0.01, "flat from 20Hz to 1kHz (no high-pass)");
    return;
  }
  printf("  DSP EQ bytes written: %d, high-pass response at fs %.0f Hz:", eq_writes, fs);
  printf(" %.0fHz %.1fdB, %.0fHz %.1fdB, %.0fHz %.1fdB, 1kHz %.2fdB, 10kHz %.2fdB\n",
         hpf / 2, eq_gain_db(hpf / 2, fs), hpf, eq_gain_db(hpf, fs), hpf * 2, eq_gain_db(hpf * 2, fs),
         eq_gain_db(1000, fs), eq_gain_db(10000, fs));
  check(eq_writes == 80, "4 biquads (80 bytes) written to book 0xAA page 0x24");
  check(fabs(eq_gain_db(hpf, fs) + 3.01) < 0.2, "-3dB at the cutoff (Butterworth)");
  double octave = -10 * log10(1 + pow(2, 2 * order)); // Butterworth one octave below
  printf("  expected one octave below for order %d: %.1fdB\n", order, octave);
  check(fabs(eq_gain_db(hpf / 2, fs) - octave) < 0.3, "Butterworth slope one octave below (order 2: -12.3dB, 4: -24.1dB)");
  check(fabs(eq_gain_db(1000, fs)) < 0.1, "flat at 1kHz");
}

/* ---------- checks for the UART stream mode ---------- */
static void check_uart_stream(void) {
  size_t frames = i2s_count / 4, f = 0, matched = 0, mismatched = 0;
  long expect = 0;

  // skip probe pattern and silence until the first streamed sample
  while (f < frames) {
    const uint8_t *b = &i2s_bytes[f * 4];
    int16_t l = (int16_t)((b[0] << 8) | b[1]);
    if (l == stream_pattern(0)) break;
    f++;
  }
  for (; f < frames && expect < STREAM_SAMPLES; f++, expect++) {
    const uint8_t *b = &i2s_bytes[f * 4];
    int16_t l = (int16_t)((b[0] << 8) | b[1]);
    int16_t r = (int16_t)((b[2] << 8) | b[3]);
    if (l == stream_pattern(expect) && r == l) matched++;
    else mismatched++;
  }
  printf("  PC sent %ld bytes, board says received %ld, first flow free %s\n",
         stream_sent, flow_recv - flow_base, flow_base >= 0 ? "seen" : "NEVER seen");
  printf("  streamed samples played in order: %zu / %d, wrong: %zu\n", matched, STREAM_SAMPLES, mismatched);
  check(flow_base >= 0, "board sends flow messages (0x02 free recv)");
  check(stream_sent == stream_bytes, "flow control let the whole file through");
  check(flow_recv - flow_base == stream_sent, "board received every byte (no RX overrun)");
  check(matched == STREAM_SAMPLES && mismatched == 0, "every sample came out of I2S, in order, L == R");
  if (stream_ulaw) {
    long loudest = getenv("VOLUME_LOUDEST") ? strtol(getenv("VOLUME_LOUDEST"), NULL, 0) : 0x30;
    int saw_50 = 0;
    printf("  DIG_VOL writes:");
    for (int i = 0; i < vol_writes; i++) {
      printf(" 0x%02X", vol_log[i]);
      if (vol_log[i] == 0x50) saw_50 = 1;
    }
    printf(" (cap 0x%02lX)\n", loudest);
    check(saw_50, "volume command 0x50 (-16dB) applied");
    check(vol_writes > 0 && vol_log[vol_writes - 1] == (0x10 < loudest ? loudest : 0x10),
          "volume command above the cap clamped to the speaker cap");
    check(saw_vol_msg, "board printed the applied volume (volume -16.0dB)");
    events[n_events] = 0;
    printf("  register events (V = volume, B = loudness biquad): %s\n", events);
    // last command: louder (0x50 -> cap 0x30): the bass boost must drop BEFORE the volume rises
    check(n_events >= 2 && events[n_events - 1] == 'V' && events[n_events - 2] == 'B',
          "going louder: loudness biquad rewritten before the volume");
    printf("  loudness after max volume: 30Hz %+.2fdB\n", loudness_db(30));
    check(fabs(loudness_db(30)) < 0.3, "no bass boost at max volume (cone margin used up)");
  }
}

/* ---------- checks on the recorded I2S byte stream ---------- */
static void check_stream(int pvdd_test) {
  size_t frames = i2s_count / 4, mismatched = 0, nonzero = 0, crossings = 0, first_tone = 0, last_cross = 0;
  int16_t peak = 0, prev = 0;

  for (size_t f = 0; f < frames; f++) {
    const uint8_t *b = &i2s_bytes[f * 4];
    int16_t l = (int16_t)((b[0] << 8) | b[1]);
    int16_t r = (int16_t)((b[2] << 8) | b[3]);
    if (l == (int16_t)0x8000 && r == 0) continue; // probe pattern
    if (l != r) mismatched++;
    if (l != 0) nonzero++;
    if (l > peak) peak = l;
    if (nonzero && prev < 0 && l >= 0) { // rising zero crossing (the table has exact zeros)
      if (crossings++ == 0) first_tone = f;
      last_cross = f;
    }
    prev = l;
  }
  printf("  I2S bytes from the ISR: %zu (%zu frames), tone frames %zu, peak %d, L != R frames %zu\n",
         i2s_count, frames, nonzero, peak, mismatched);
  check(frames > 100, "ISR keeps feeding USART1 (UDRE interrupt alive)");
  // A re-init refills the ring while the ISR reads it: one torn frame per
  // recovery is expected (the amp is being restarted at that moment)
  check(mismatched <= (pvdd_test ? 2u : 0u), "every frame is L_hi L_lo R_hi R_lo with L == R (mono)");
  check(nonzero > 0 && peak > 9000 && peak <= 10000, "tone reaches the ring, peak ~10000");
  double tone_hz = crossings > 1 ? (crossings - 1) * (F_CPU / 64.0 / 6.0) / (double)(last_cross - first_tone) : 0;
  printf("  tone frequency at fs = 41666 Hz: %.1f Hz over %zu periods\n", tone_hz, crossings ? crossings - 1 : 0);
  check(tone_hz > 435 && tone_hz < 445, "tone is 440Hz +-1%");
}

int main(int argc, char **argv) {
  const char *elf = argc > 1 ? argv[1] : "build/artifacts/main.bin";
  double seconds = argc > 2 ? atof(argv[2]) : 0.6;
  int pvdd_test = argc > 3 && !strcmp(argv[3], "pvdd-cut"); // cut at 30%, back at 60% of the run
  // play STREAM_SAMPLES sent over UART0: "stream" = mu-law @500k, "stream-s16" = s16 @1M
  stream_test = argc > 3 && !strncmp(argv[3], "stream", 6);
  stream_ulaw = stream_test && strcmp(argv[3], "stream-s16") != 0;
  stream_bytes = (long)STREAM_SAMPLES * (stream_ulaw ? 1 : 2) + (stream_ulaw ? CMD_BYTES : 0);
  fault_test = argc > 3 && !strcmp(argv[3], "dc-fault"); // DC fault injected at 30% of the run
  elf_firmware_t fw = {0};

  if (elf_read_firmware(elf, &fw)) {
    fprintf(stderr, "cannot read %s\n", elf);
    return 2;
  }
  avr = avr_make_mcu_by_name("atmega1284p");
  avr_init(avr);
  fw.frequency = F_CPU;
  avr_load_firmware(avr, &fw);
  avr->frequency = F_CPU;

  uint32_t flags = 0;
  avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &flags);
  avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('1'), &flags);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), uart0_hook, NULL);
  uart0_in = avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_INPUT);
  if (stream_test) avr_cycle_timer_register(avr, 1000, stream_feed, NULL);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('1'), UART_IRQ_OUTPUT), uart1_hook, NULL);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('C'), IOPORT_IRQ_PIN2), pdn_hook, NULL);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), IOPORT_IRQ_PIN5), lrclk_hook, NULL);

  static const char *names[] = { "tas.in", "tas.out", "tas.status" };
  tas_irq = avr_alloc_irq(&avr->irq_pool, 0, TWI_IRQ_COUNT, names);
  avr_irq_register_notify(tas_irq + TWI_IRQ_OUTPUT, tas_twi_hook, NULL);
  avr_connect_irq(tas_irq + TWI_IRQ_INPUT, avr_io_getirq(avr, AVR_IOCTL_TWI_GETIRQ(0), TWI_IRQ_INPUT));
  avr_connect_irq(avr_io_getirq(avr, AVR_IOCTL_TWI_GETIRQ(0), TWI_IRQ_OUTPUT), tas_irq + TWI_IRQ_OUTPUT);
  fix_twint_sticky();
  tas_reset();

  avr_cycle_count_t limit = (avr_cycle_count_t)(seconds * F_CPU);
  if (fault_test) {
    fault_at = limit * 3 / 10;
    avr_cycle_timer_register(avr, fault_at, inject_fault, NULL);
  }
  if (pvdd_test) {
    pvdd_cut_at = limit * 3 / 10;
    pvdd_back_at = limit * 6 / 10;
    avr_cycle_timer_register(avr, pvdd_cut_at, pvdd_off, NULL);
    avr_cycle_timer_register(avr, pvdd_back_at, pvdd_on, NULL);
  }
  int state = cpu_Running;
  while (avr->cycle < limit && state != cpu_Done && state != cpu_Crashed) {
    state = avr_run(avr);
  }

  printf("\n\n=== virtual bench, %.2f s simulated ===\n", MS(avr->cycle) / 1000.0);
  check(state != cpu_Crashed && state != cpu_Done, "firmware still running (no crash, no exit)");
  printf("  PDN pulses %d (shortest low %.1f ms), shortest PDN high -> first I2C ACK %.1f ms, NACKs %lu\n",
         pdn_pulses, MS(pdn_low_min), MS(ack_gap_min), nacks);
  check(pdn_level == 1 && pdn_pulses > 0 && MS(pdn_low_min) >= 19.9, "every PDN pulse low >= 20ms, ends high");
  check(first_i2c_ack && MS(ack_gap_min) >= 5.0, "no I2C to the amp within 5ms of any PDN release");
  double half = lrclk_edges > 1 ? (double)(lrclk_last - lrclk_first) / (double)(lrclk_edges - 1) : 0;
  printf("  LRCLK edges %lu, average half period %.3f cycles -> fs %.1f Hz\n",
         lrclk_edges, half, half > 0 ? F_CPU / (2.0 * half) : 0.0);
  check(lrclk_edges > 100, "LRCLK toggles on PD5 (Timer1 OC1A)");
  check(half > 191.9 && half < 192.1, "LRCLK half period = 32 * (UBRR + 1) = 192 cycles (fs 41666 Hz)");
  check(hiz_seen && lrclk_edges_at_first_hiz > 0, "I2S clocks running before the first HiZ/DSP enable");
  printf("  amp register writes: %lu, final book %u page %u\n", writes, book, page);
  check(book == 0 && page == 0, "back on book 0 / page 0");
  check(page0[0x02] == 0x04, "DEVICE_CTRL_1 = 0x04 (PBTL)");
  if (getenv("HPF_HZ")) check_highpass(atof(getenv("HPF_HZ")), getenv("HPF_ORDER") ? atoi(getenv("HPF_ORDER")) : 4);
  if (getenv("LPF_HZ")) check_lowpass(atof(getenv("LPF_HZ")));
  if (getenv("LOUDNESS_DB_EXPECT") && !stream_test) {
    double want = atof(getenv("LOUDNESS_DB_EXPECT"));
    printf("  loudness shelf (BQ4) at the default volume: 30Hz %+.2fdB, 150Hz %+.2fdB, 1kHz %+.2fdB (expect +%.1f in the bass)\n",
           loudness_db(30), loudness_db(150), loudness_db(1000), want);
    check(fabs(loudness_db(30) - want) < 0.3 && fabs(loudness_db(1000)) < 0.3, "loudness bass shelf matches the table");
  }
  if (fault_test) {
    printf("  DC fault injected at %.1f s, FAULT_CLEAR writes after it: %lu\n", MS(fault_at) / 1000.0, fault_clears_after);
    check(saw_speaker_fault, "firmware reported SPEAKER FAULT with the channel fault");
    check(fault_clears_after == 0, "output fault never cleared (stays latched off)");
    check(page0[0x03] == 0x02, "DEVICE_CTRL_2 forced to HiZ");
  } else {
    check(page0[0x03] == 0x03, "DEVICE_CTRL_2 = 0x03 (Play, DSP on, unmuted)");
  }
  check(page0[0x33] == 0x30, "SAP_CTRL1 = 0x30 (left-justified, 16-bit)");
  check(page0[0x34] == 0x00, "SAP_CTRL2 = 0x00 (no data offset)");
  check(page0[0x28] == 0x00 && page0[0x29] == 0x00, "rate auto detection (SIG_CH_CTRL = CLOCK_DET_CTRL = 0x00)");
  if (!stream_test) check(page0[0x4C] == 0x40, "DIG_VOL = 0x40 (-8dB)"); // the stream test changes it
  long again = getenv("AGAIN") ? strtol(getenv("AGAIN"), NULL, 0) : 0x1F;
  printf("  speaker profile: AGAIN expected 0x%02lX (-%.1fdB, full scale %.2fV peak)\n",
         again, again * 0.5, 29.5 * pow(10, -again * 0.5 / 20));
  check(page0[0x54] == again, "AGAIN = speaker profile value (power cap)");
  check(page0[0x61] == 0x0B && page0[0x60] == 0x01, "ADR pin switched to FAULTZ output");
  check(page0[0x46] == 0x01 && page0[0x7D] == 0x11 && page0[0x7E] == 0xFF && page1[0x51] == 0x05,
        "factory values (0x46, 0x7D, 0x7E, page1 0x51) written");
  if (stream_test) check_uart_stream();
  else check_stream(pvdd_test);
  check(underrun_lines == 0, "status lines report underruns=00");
  if (pvdd_test) {
    printf("  PVDD cut at %.1f s, back at %.1f s, register resets seen: %lu\n",
           MS(pvdd_cut_at) / 1000.0, MS(pvdd_back_at) / 1000.0, resets);
    check(saw_lost, "firmware reported the amp lost while PVDD was off");
    check(saw_reinit_ok && resets >= 2, "firmware re-initialized the amp when PVDD came back");
  }
  printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL CHECKS PASSED", failures, failures == 1 ? "" : "s");
  return failures ? 1 : 0;
}

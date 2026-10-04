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
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "avr_ioport.h"
#include "avr_timer.h"
#include "avr_twi.h"
#include "avr_uart.h"
#include "sim_avr.h"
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
static int pdn_level;
static avr_cycle_count_t pdn_low_at, pdn_high_at, pdn_low_len;

static void pdn_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  if (value && !pdn_level) {
    pdn_high_at = avr->cycle;
    pdn_low_len = avr->cycle - pdn_low_at;
  } else if (!value && pdn_level) {
    pdn_low_at = avr->cycle;
  }
  pdn_level = value ? 1 : 0;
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

/* ---------- consoles ---------- */
static char line[128];
static size_t line_len;
static int underrun_lines;

static void uart0_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  putchar((int)value);
  if (value == '\n' || line_len == sizeof(line) - 1) {
    line[line_len] = 0;
    if (strstr(line, "underruns=") && !strstr(line, "underruns=00")) underrun_lines++;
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
static int selected, reg_ptr_set;
static uint8_t reg_ptr;
static unsigned long writes, nacks;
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
  if (book != 0) return;
  if (page == 0 && reg == 0x01) {
    if (val & 0x01) tas_reset();
    return; // self clearing
  }
  if (page == 0 && reg == 0x03 && (val & 0x03) == 0x02 && !hiz_seen) {
    hiz_seen = 1;
    lrclk_edges_at_first_hiz = lrclk_edges;
  }
  if (page == 0 && reg == 0x78) return; // FAULT_CLEAR
  cur_page()[reg] = val;
}

static uint8_t tas_read(uint8_t reg) {
  if (reg == 0x00) return page;
  if (reg == 0x7F) return book;
  if (page == 0) {
    switch (reg) {
    case 0x67: return 0x00;                  // DIE_ID (real value unknown)
    case 0x68: return page0[0x03] & 0x03;    // POWER_STATE follows CTRL_STATE
    case 0x39: return lrclk_edges ? 0x08 : 0x04; // PLL locked / BCK missing
    case 0x37: case 0x38: return 0x00;       // not modelled (no SCLK in sim)
    case 0x70: case 0x71: case 0x72: case 0x73: return 0x00;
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
      if (!pdn_level) { nacks++; return; } // chip in shutdown: no ACK
      selected = v.u.twi.addr;
      if (!first_i2c_ack) first_i2c_ack = avr->cycle;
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

/* ---------- checks on the recorded I2S byte stream ---------- */
static void check_stream(void) {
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
  printf("  I2S bytes from the ISR: %zu (%zu frames), tone frames %zu, peak %d\n",
         i2s_count, frames, nonzero, peak);
  check(frames > 100, "ISR keeps feeding USART1 (UDRE interrupt alive)");
  check(mismatched == 0, "every frame is L_hi L_lo R_hi R_lo with L == R (mono)");
  check(nonzero > 0 && peak > 9000 && peak <= 10000, "tone reaches the ring, peak ~10000");
  double tone_hz = crossings > 1 ? (crossings - 1) * (F_CPU / 64.0 / 6.0) / (double)(last_cross - first_tone) : 0;
  printf("  tone frequency at fs = 41666 Hz: %.1f Hz over %zu periods\n", tone_hz, crossings ? crossings - 1 : 0);
  check(tone_hz > 435 && tone_hz < 445, "tone is 440Hz +-1%");
}

int main(int argc, char **argv) {
  const char *elf = argc > 1 ? argv[1] : "build/artifacts/main.bin";
  double seconds = argc > 2 ? atof(argv[2]) : 0.6;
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
  int state = cpu_Running;
  while (avr->cycle < limit && state != cpu_Done && state != cpu_Crashed) {
    state = avr_run(avr);
  }

  printf("\n\n=== virtual bench, %.2f s simulated ===\n", MS(avr->cycle) / 1000.0);
  check(state != cpu_Crashed && state != cpu_Done, "firmware still running (no crash, no exit)");
  printf("  PDN low for %.1f ms, first I2C ACK %.1f ms after PDN high, NACKs while PDN low: %lu\n",
         MS(pdn_low_len), MS(first_i2c_ack - pdn_high_at), nacks);
  check(pdn_level == 1 && MS(pdn_low_len) >= 19.9, "PDN pulsed low >= 20ms then high");
  check(first_i2c_ack && MS(first_i2c_ack - pdn_high_at) >= 5.0, "no I2C to the amp within 5ms of PDN high");
  double half = lrclk_edges > 1 ? (double)(lrclk_last - lrclk_first) / (double)(lrclk_edges - 1) : 0;
  printf("  LRCLK edges %lu, average half period %.3f cycles -> fs %.1f Hz\n",
         lrclk_edges, half, half > 0 ? F_CPU / (2.0 * half) : 0.0);
  check(lrclk_edges > 100, "LRCLK toggles on PD5 (Timer1 OC1A)");
  check(half > 191.9 && half < 192.1, "LRCLK half period = 32 * (UBRR + 1) = 192 cycles (fs 41666 Hz)");
  check(hiz_seen && lrclk_edges_at_first_hiz > 0, "I2S clocks running before the first HiZ/DSP enable");
  printf("  amp register writes: %lu, final book %u page %u\n", writes, book, page);
  check(book == 0 && page == 0, "back on book 0 / page 0");
  check(page0[0x02] == 0x04, "DEVICE_CTRL_1 = 0x04 (PBTL)");
  check(page0[0x03] == 0x03, "DEVICE_CTRL_2 = 0x03 (Play, DSP on, unmuted)");
  check(page0[0x33] == 0x30, "SAP_CTRL1 = 0x30 (left-justified, 16-bit)");
  check(page0[0x34] == 0x00, "SAP_CTRL2 = 0x00 (no data offset)");
  check(page0[0x28] == 0x00 && page0[0x29] == 0x00, "rate auto detection (SIG_CH_CTRL = CLOCK_DET_CTRL = 0x00)");
  check(page0[0x4C] == 0x40, "DIG_VOL = 0x40 (-8dB)");
  check(page0[0x54] == 0x1F, "AGAIN = 0x1F (-15.5dB, full scale = 4.95V peak, speaker cap)");
  check(page0[0x61] == 0x0B && page0[0x60] == 0x01, "ADR pin switched to FAULTZ output");
  check(page0[0x46] == 0x01 && page0[0x7D] == 0x11 && page0[0x7E] == 0xFF && page1[0x51] == 0x05,
        "factory values (0x46, 0x7D, 0x7E, page1 0x51) written");
  check_stream();
  check(underrun_lines == 0, "status lines report underruns=00");
  printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL CHECKS PASSED", failures, failures == 1 ? "" : "s");
  return failures ? 1 : 0;
}

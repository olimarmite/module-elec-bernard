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
#include "avr_spi.h"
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

/* ---------- fake SD card (SPI, SDHC) holding a tools/sdcard.py image ---------- */
/* Track 1 and 3 are valid (WAV PCM 16-bit mono 41667 Hz, known sample
 * patterns), track 2 is 44.1 kHz and must be skipped. The playlist loops. */
#define SD_DIR_SECTORS 64
#define SD_T1 6000
#define SD_T3 4000
static int sd_test;
static uint8_t *sd_img;
static uint32_t sd_sectors;
static int sd_cs = 1, sd_ready, sd_acmd, sd_acmd41_calls;
static uint8_t sd_frame[6];
static int sd_frame_len;
static uint8_t sd_out[2048];
static int sd_out_head, sd_out_tail;
static int sd_streaming;
static uint32_t sd_stream_lba;
static unsigned long sd_cmd18, sd_cmd12, sd_cmd17, sd_bad_stop;
static avr_irq_t *spi_in;
static avr_cycle_count_t key_at, takeover_at, playing_after_key;
static int saw_skip_msg, saw_takeover_msg, sd_playing_msgs, sd_any_playing, sd_any_skip;

static int16_t sd_pattern(int track, long i) { // odd values: never 0, never the probe pattern
  return (int16_t)(((track * 7919L + i * 37L) % 30000L - 15000L) | 1);
}

static uint32_t crc32_buf(const uint8_t *p, size_t n) {
  uint32_t c = 0xFFFFFFFFu;
  while (n--) {
    c ^= *p++;
    for (int b = 0; b < 8; b++) c = (c >> 1) ^ (0xEDB88320u & -(c & 1));
  }
  return c ^ 0xFFFFFFFFu;
}

static void put16(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *p, uint32_t v) { put16(p, v); put16(p + 2, v >> 16); }

static uint32_t sd_add_track(uint32_t lba, int index, int track, long samples, uint32_t rate, const char *title) {
  uint8_t *w = sd_img + (size_t)lba * 512;
  uint32_t data = (uint32_t)samples * 2;
  memcpy(w, "RIFF", 4); put32(w + 4, 36 + data); memcpy(w + 8, "WAVEfmt ", 8); put32(w + 16, 16);
  put16(w + 20, 1); put16(w + 22, 1); put32(w + 24, rate); put32(w + 28, rate * 2); put16(w + 32, 2);
  put16(w + 34, 16); memcpy(w + 36, "data", 4); put32(w + 40, data);
  for (long i = 0; i < samples; i++) put16(w + 44 + i * 2, (uint16_t)sd_pattern(track, i));
  uint8_t *e = sd_img + 512 + index * 128; // version 2 entry
  put32(e, lba); put32(e + 4, 44 + data); put32(e + 8, 44); put32(e + 12, data);
  put32(e + 16, (uint32_t)(samples * 1000 / 41667)); strcpy((char *)e + 20, title);
  strcpy((char *)e + 60, "Bench"); strcpy((char *)e + 96, "Virtual");
  return lba + (44 + data + 511) / 512;
}

static int sd_external; // SD_IMAGE=card.img: an image made by tools/sdcard.py

static void sd_make_image(void) {
  const char *path = getenv("SD_IMAGE");
  if (path) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(2); }
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    sd_sectors = (uint32_t)((size + 511) / 512);
    sd_img = calloc(sd_sectors, 512);
    if (fread(sd_img, 1, (size_t)size, f) != (size_t)size) { perror(path); exit(2); }
    fclose(f);
    sd_external = 1;
    return;
  }
  sd_sectors = 1024;
  sd_img = calloc(sd_sectors, 512);
  uint32_t lba = SD_DIR_SECTORS;
  lba = sd_add_track(lba, 0, 1, SD_T1, 41667, "pattern one");
  lba = sd_add_track(lba, 1, 2, 2000, 44100, "wrong rate");
  lba = sd_add_track(lba, 2, 3, SD_T3, 41667, "pattern three");
  memcpy(sd_img, "BRNRDSD1", 8); put16(sd_img + 8, 2); put16(sd_img + 10, 3); put32(sd_img + 12, 41667);
  put16(sd_img + 16, SD_DIR_SECTORS); put32(sd_img + 20, lba); put32(sd_img + 24, crc32_buf(sd_img + 512, 3 * 128));
}

static void sd_push(uint8_t b) {
  sd_out[sd_out_head] = b;
  sd_out_head = (sd_out_head + 1) % (int)sizeof(sd_out);
}

static void sd_push_block(const uint8_t *data, int n, int gap) {
  for (int i = 0; i < gap; i++) sd_push(0xFF); // access time
  sd_push(0xFE);
  for (int i = 0; i < n; i++) sd_push(data[i]);
  sd_push(0x5A); sd_push(0xA5); // CRC (not checked)
}

static void sd_command(void) {
  uint8_t cmd = sd_frame[0] & 0x3F;
  uint32_t arg = (uint32_t)sd_frame[1] << 24 | sd_frame[2] << 16 | sd_frame[3] << 8 | sd_frame[4];
  int acmd = sd_acmd;
  sd_acmd = 0;
  sd_out_head = sd_out_tail = 0;
  if (cmd == 12) { // stop: stuff byte, R1, a little busy
    sd_cmd12++;
    if (!sd_streaming) sd_bad_stop++;
    sd_streaming = 0;
    sd_push(0x3C); sd_push(0x00); sd_push(0x00); sd_push(0x00); sd_push(0xFF);
    return;
  }
  sd_push(0xFF); // Ncr
  if (acmd && cmd == 41) {
    sd_ready = ++sd_acmd41_calls >= 3;
    sd_push(sd_ready ? 0x00 : 0x01);
    return;
  }
  uint8_t idle = sd_ready ? 0x00 : 0x01;
  switch (cmd) {
  case 0: sd_ready = 0; sd_acmd41_calls = 0; sd_push(0x01); break;
  case 8: sd_push(idle); sd_push(0); sd_push(0); sd_push(0x01); sd_push((uint8_t)arg); break;
  case 55: sd_acmd = 1; sd_push(idle); break;
  case 58: sd_push(idle); sd_push(0xC0); sd_push(0xFF); sd_push(0x80); sd_push(0x00); break; // CCS: SDHC
  case 9: { // CSD v2: C_SIZE 1023 -> 512 MB
    uint8_t csd[16] = {0x40, 0x0E, 0x00, 0x32, 0x5B, 0x59, 0x00, 0x00, 0x03, 0xFF, 0x7F, 0x80, 0x0A, 0x40, 0x00, 0x01};
    sd_push(0x00); sd_push_block(csd, 16, 2);
    break;
  }
  case 10: {
    uint8_t cid[16] = {0x42, 'S', 'M', 'F', 'A', 'K', 'E', 'S', 0x10, 1, 2, 3, 4, 0x01, 0x8A, 0x01};
    sd_push(0x00); sd_push_block(cid, 16, 2);
    break;
  }
  case 17:
    sd_cmd17++;
    if (!sd_ready || arg >= sd_sectors) { sd_push(0x40); break; } // parameter error
    sd_push(0x00); sd_push_block(sd_img + (size_t)arg * 512, 512, 20);
    break;
  case 18:
    sd_cmd18++;
    if (!sd_ready || arg >= sd_sectors) { sd_push(0x40); break; }
    sd_push(0x00);
    sd_streaming = 1;
    sd_stream_lba = arg;
    break;
  default: sd_push(0x04); break; // illegal command
  }
}

// SD_REMOVE=1: the card is pulled out at 40% of the run, MISO reads 0xFF (pull-up)
static int sd_remove_test, sd_removed, removed_detected;
static size_t i2s_at_detection;
static size_t i2s_count; // I2S bytes recorded (defined with the I2S capture below)
static avr_cycle_count_t sd_pull(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)when; (void)param;
  sd_removed = 1;
  return 0;
}

static void sd_spi_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  uint8_t reply = 0xFF;
  if (sd_removed) {
    avr_raise_irq(spi_in, 0xFF);
    return;
  }
  if (!sd_cs) {
    if (sd_frame_len > 0 || (value & 0xC0) == 0x40) { // command frame from the AVR
      sd_frame[sd_frame_len++] = (uint8_t)value;
      if (sd_frame_len == 6) {
        sd_frame_len = 0;
        sd_command();
      }
      if (sd_streaming && sd_out_head != sd_out_tail) { // data keeps flowing during the frame
        reply = sd_out[sd_out_tail];
        sd_out_tail = (sd_out_tail + 1) % (int)sizeof(sd_out);
      }
    } else {
      if (sd_out_head == sd_out_tail && sd_streaming && sd_stream_lba < sd_sectors) {
        sd_push_block(sd_img + (size_t)sd_stream_lba * 512, 512, 6);
        sd_stream_lba++;
      }
      if (sd_out_head != sd_out_tail) {
        reply = sd_out[sd_out_tail];
        sd_out_tail = (sd_out_tail + 1) % (int)sizeof(sd_out);
      }
    }
  }
  avr_raise_irq(spi_in, reply);
}

static void sd_cs_hook(avr_irq_t *irq, uint32_t value, void *param) {
  (void)irq; (void)param;
  sd_cs = value != 0;
  if (sd_cs) {
    sd_frame_len = 0;
    if (!sd_streaming) sd_out_head = sd_out_tail = 0;
  }
}

// Console input while the SD plays: a key, then a burst that looks like a PC stream
static int burst_left;
static avr_cycle_count_t sd_inject(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a;
  if (param == (void *)1) {
    key_at = when;
    avr_raise_irq(uart0_in, 'n');
    return 0;
  }
  if (burst_left == 40) takeover_at = when;
  if (burst_left-- > 0) {
    avr_raise_irq(uart0_in, 0xFF);
    return when + 360;
  }
  return 0;
}

// SD_PAUSE=1: space (pause) then space (resume) while track 1 plays
static int sd_pause_test, pause_keys;
static avr_cycle_count_t pause_scheduled;
static avr_cycle_count_t sd_space(avr_t *a, avr_cycle_count_t when, void *param) {
  (void)a; (void)param; (void)when;
  avr_raise_irq(uart0_in, ' ');
  pause_keys++;
  return 0;
}

/* ---------- consoles ---------- */
static char line[128];
static size_t line_len;
static int underrun_lines, saw_lost, saw_reinit_ok, saw_speaker_fault, saw_vol_msg;
static int saw_dsp_verified, saw_dsp_failed, shelf_readback_ok, shelf_readback_bad;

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
    if (sd_removed && strstr(line, "no playable track") && !removed_detected) {
      removed_detected = 1;
      i2s_at_detection = i2s_count;
    }
    if (strstr(line, "amp lost")) saw_lost = 1;
    if (strstr(line, "re-init -> 0x00")) saw_reinit_ok = 1;
    if (strstr(line, "SPEAKER FAULT chan=0x08")) saw_speaker_fault = 1;
    if (strstr(line, "volume -16.0dB")) saw_vol_msg = 1;
    if (strstr(line, "-> DSP verified")) saw_dsp_verified = 1;
    if (strstr(line, "DSP CHECK FAILED") || strstr(line, "MISMATCH, ")) saw_dsp_failed = 1;
    if (strstr(line, "bass shelf readback ok")) shelf_readback_ok++;
    if (strstr(line, "sd: track 2 skipped: not WAV")) saw_skip_msg = 1;
    if (strstr(line, "sd: playing ")) sd_any_playing++;
    if (strstr(line, "skipped")) sd_any_skip++;
    if (strstr(line, "sd: playing 1/3: Bench - pattern one")) {
      sd_playing_msgs++;
      if (sd_pause_test && !pause_scheduled) {
        pause_scheduled = avr->cycle;
        // distinct params: simavr replaces a timer registered again with the same callback + param
        // the bench I2S runs ~5000 frames/s: track 1 (6000 frames) plays for ~1.2 s once primed
        avr_cycle_timer_register(avr, avr->cycle + F_CPU / 2, sd_space, (void *)1);      // +500 ms: pause
        avr_cycle_timer_register(avr, avr->cycle + F_CPU / 10 * 8, sd_space, (void *)2); // +800 ms: resume
      }
    }
    if (strstr(line, "sd: next track") && key_at && !playing_after_key) playing_after_key = avr->cycle;
    if (strstr(line, "PC stream: SD playback stopped")) saw_takeover_msg = 1;
    if (strstr(line, "bass shelf readback MISMATCH") || strstr(line, "bass shelf readback ->")) shelf_readback_bad++;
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
  if (book == 0xAA && page == 0x24) return eq_page[reg]; // DSP readback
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

/* DSP check against tools/gen_dsp.py: <dsp_gen.h>.expect lists the fixed EQ
 * response (BQ1..BQ3) and the bass shelf table. The bytes the firmware wrote to
 * the fake chip must give exactly that response, and BQ4 the shelf gain of the
 * volume the chip ends with. */
static void check_dsp(const char *path) {
  const double fs = F_CPU / 384.0;
  FILE *in = fopen(path, "r");
  char kind[16];
  double a, b;
  int table[256], n_table = 0, fixed_ok = 1, n_fixed = 0;

  if (!in) {
    check(0, "DSP expectation file readable");
    return;
  }
  printf("  DSP EQ bytes written: %d; fixed EQ (BQ1..3) vs generator:", eq_writes);
  while (fscanf(in, "%15s %lf %lf", kind, &a, &b) >= 2) {
    if (!strcmp(kind, "fixed")) {
      double got = eq_gain_db(a, fs);
      printf(" %.0fHz %+.2f/%+.2f", a, got, b);
      if (fabs(got - b) > 0.05) fixed_ok = 0;
      n_fixed++;
    } else if (!strcmp(kind, "shelf_x2") && n_table < 256) {
      table[n_table++] = (int)b;
    }
  }
  fclose(in);
  printf("\n");
  check(eq_writes >= 80, "4 EQ biquads (80 bytes) written to book 0xAA page 0x24");
  check(n_fixed > 0 && fixed_ok, "fixed EQ response = generator (+-0.05dB)");
  int idx = page0[0x4C] - 0x30;
  if (idx >= n_table) idx = n_table - 1;
  double want = idx >= 0 && n_table ? table[idx] / 2.0 : 0;
  printf("  bass shelf (BQ4) at final volume 0x%02X: 10Hz %+.2fdB, 2kHz %+.2fdB (table %+.1fdB)\n",
         page0[0x4C], loudness_db(10), loudness_db(2000), want);
  check(fabs(loudness_db(10) - want) < 0.3 && fabs(loudness_db(2000)) < 0.1, "bass shelf matches the table for the volume");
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
  }
}

/* ---------- checks for the SD card mode ---------- */
static void check_sd(void) {
  if (sd_external) { // real image: played without a refusal, audio on I2S, no underrun
    size_t nonzero = 0;
    for (size_t f = 0; f < i2s_count / 4; f++) {
      const uint8_t *b = &i2s_bytes[f * 4];
      if (b[0] | b[1]) nonzero++;
    }
    printf("  SD image: %d \"sd: playing\" lines, %d skipped, %zu non-silent frames\n", sd_any_playing,
           sd_any_skip, nonzero);
    check(sd_any_playing >= 1 && sd_any_skip == 0, "tools/sdcard.py image: tracks accepted and played");
    check(nonzero > 1000, "audio from the card reaches I2S");
    return;
  }
  if (sd_remove_test) {
    size_t after = (i2s_count - i2s_at_detection) / 4;
    printf("  card pulled out: detected %d, I2S frames after it %zu\n", removed_detected, after);
    check(removed_detected, "card pulled out while playing: \"no playable track\"");
    check(removed_detected && after > 2000, "the firmware keeps running after it (I2S fed)");
    return;
  }
  size_t frames = i2s_count / 4, f = 0, matched = 0;
  long i = 0, expect = SD_T1 + SD_T3 + 200;
  int bad_lr = 0;

  while (f < frames) { // first sample of track 1
    const uint8_t *b = &i2s_bytes[f * 4];
    if ((int16_t)((b[0] << 8) | b[1]) == sd_pattern(1, 0)) break;
    f++;
  }
  size_t start = f;
  size_t silent = 0;
  for (; f < frames && i < expect; f++, i++) { // track 1, then 3 right after (2 skipped), then 1 again
    const uint8_t *b = &i2s_bytes[f * 4];
    int16_t l = (int16_t)((b[0] << 8) | b[1]);
    int16_t r = (int16_t)((b[2] << 8) | b[3]);
    if (sd_pause_test && l == 0 && r == 0) { // paused: silence, the samples go on after it
      silent++;
      i--;
      continue;
    }
    int16_t want = i < SD_T1 ? sd_pattern(1, i) : i < SD_T1 + SD_T3 ? sd_pattern(3, i - SD_T1)
                                                                    : sd_pattern(1, i - SD_T1 - SD_T3);
    if (l != r) bad_lr++;
    if (l == want) matched++;
    else break;
  }
  printf("  SD: CMD17 %lu, CMD18 %lu, CMD12 %lu (%lu outside a stream); first track 1 sample at frame %zu\n",
         sd_cmd17, sd_cmd18, sd_cmd12, sd_bad_stop, start);
  printf("  SD: samples in order (track 1, track 3, track 1 again): %zu / %ld\n", matched, expect);
  check(start < frames, "SD track 1 reaches I2S");
  if (sd_pause_test) {
    size_t z = start, zn = 0, zfirst = 0;
    for (; z < frames; z++) {
      const uint8_t *b = &i2s_bytes[z * 4];
      if (!(b[0] | b[1] | b[2] | b[3])) { if (!zn) zfirst = z; zn++; }
    }
    printf("  pause: silent frames after track 1 start: %zu, first at frame %zu (track 1 starts at %zu, %zu frames recorded)\n",
           zn, zfirst, start, frames);
    printf("  pause: %d keys, %zu silent frames inside the checked samples\n", pause_keys, silent);
    check(pause_keys == 2 && silent > 100, "space pauses (silence), space resumes");
  }
  check(matched == (size_t)expect && !bad_lr, "tracks 1 -> 3 -> 1 gapless, in order, sample exact, L == R");
  check(saw_skip_msg, "track 2 (44.1 kHz) refused: \"sd: track 2 skipped: not WAV...\"");
  check(sd_cmd18 >= 4 && sd_bad_stop == 0, "continuous reads (CMD18), each stopped with CMD12");
  // the key debounce counts I2S frames (10 ms on the board), the bench I2S runs ~11x slower
  printf("  key 'n' at %.0f ms -> \"sd: next track\" %.1f ms later\n", MS(key_at),
         playing_after_key ? MS(playing_after_key - key_at) : -1.0);
  check(key_at && playing_after_key && MS(playing_after_key - key_at) < 200, "key 'n' skips to the next track");
  check(saw_takeover_msg, "a burst of bytes on RX (PC stream) takes over the SD playback");
  check(sd_playing_msgs >= 1, "directory v2 read: \"sd: playing 1/3: Bench - pattern one\"");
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
  sd_test = argc > 3 && !strcmp(argv[3], "sd"); // fake SD card with a 3-track playlist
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
  if (sd_test) {
    sd_make_image();
    spi_in = avr_io_getirq(avr, AVR_IOCTL_SPI_GETIRQ(0), SPI_IRQ_INPUT);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_SPI_GETIRQ(0), SPI_IRQ_OUTPUT), sd_spi_hook, NULL);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), IOPORT_IRQ_PIN4), sd_cs_hook, NULL);
  }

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
  sd_pause_test = sd_test && getenv("SD_PAUSE") != NULL;
  sd_remove_test = sd_test && getenv("SD_REMOVE") != NULL;
  if (sd_remove_test) avr_cycle_timer_register(avr, limit * 4 / 10, sd_pull, NULL);
  if (sd_test && !getenv("SD_IMAGE")) { // key at 70%, PC-like burst at 85% of the run
    burst_left = 40;
    avr_cycle_timer_register(avr, limit * 7 / 10, sd_inject, (void *)1);
    avr_cycle_timer_register(avr, limit * 85 / 100, sd_inject, NULL);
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
  if (getenv("DSP_EXPECT")) check_dsp(getenv("DSP_EXPECT"));
  check(saw_dsp_verified && !saw_dsp_failed, "boot DSP readback: firmware reports all 4 biquads verified");
  if (stream_test && stream_ulaw) {
    printf("  bass shelf readbacks after volume commands: %d ok, %d bad\n", shelf_readback_ok, shelf_readback_bad);
    check(shelf_readback_ok >= 2 && !shelf_readback_bad, "bass shelf read back after each volume change");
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
  long boot_vol = getenv("VOLUME") ? strtol(getenv("VOLUME"), NULL, 0) : 0x40;
  if (!stream_test) { // the stream test changes it
    printf("  DIG_VOL 0x%02X, boot volume (Makefile VOLUME) 0x%02lX\n", page0[0x4C], boot_vol);
    check(page0[0x4C] == boot_vol, "DIG_VOL = boot volume from the Makefile");
  }
  long again = getenv("AGAIN") ? strtol(getenv("AGAIN"), NULL, 0) : 0x1F;
  printf("  speaker profile: AGAIN expected 0x%02lX (-%.1fdB, full scale %.2fV peak)\n",
         again, again * 0.5, 29.5 * pow(10, -again * 0.5 / 20));
  check(page0[0x54] == again, "AGAIN = speaker profile value (power cap)");
  check(page0[0x61] == 0x0B && page0[0x60] == 0x01, "ADR pin switched to FAULTZ output");
  check(page0[0x46] == 0x01 && page0[0x7D] == 0x11 && page0[0x7E] == 0xFF && page1[0x51] == 0x05,
        "factory values (0x46, 0x7D, 0x7E, page1 0x51) written");
  if (stream_test) check_uart_stream();
  else if (sd_test) check_sd();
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

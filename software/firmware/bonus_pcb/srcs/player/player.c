#include "player.h"

#include <avr/io.h>
#include <string.h>

#include "i2s.h"
#include "sd.h"
#include "uart.h"

#define DIR_SECTORS  64
#define TITLE_LEN    40 // version 2 entry: 20 bytes of numbers, title 40, artist 36, album 32
#define ARTIST_LEN   36
#define WAV_HEADER   44 // what sdcard.py writes: RIFF, fmt (16 bytes), data
#ifndef UART_CONSOLE
#define UART_CONSOLE 1
#endif

#define CHUNK        64 // bytes moved per player_service() call (~0.1 ms of SPI at 8 MHz)
#define RING_MASK    (PLAYER_RING_SIZE - 1)
#define PRIME        (PLAYER_RING_SIZE / 2) // buffered before a track starts playing (~12 ms)
// WAV rate field: the real fs rounded (41666.7 -> 41667, as tools/sdcard.py writes it)
#define WAV_RATE     ((F_CPU / (32UL * (I2S_UBRR + 1)) + 1) / 2)

typedef enum { STATE_IDLE, STATE_START, STATE_PLAY, STATE_DEAD } state_t;

typedef struct {
  uint32_t lba;
  uint32_t data_offset;
  uint32_t data_size;
  uint32_t duration_ms;
  char title[TITLE_LEN];
  char artist[ARTIST_LEN];
} entry_t;

static uint8_t sector[512];
static uint8_t ring[PLAYER_RING_SIZE];
static uint16_t ring_head; // written by player_service
static uint16_t ring_tail; // read by player_next (also from the SD idle hook)
static uint32_t total_sectors;
static uint8_t count;
static uint8_t entry_size; // 64 (version 1) or 128 (version 2)
static uint8_t track;
static state_t state = STATE_IDLE;
static uint8_t paused;
static uint8_t primed; // ring filled enough after a start/flush: underruns count from here
static uint8_t starved;
static uint8_t failures;     // tracks failed in a row, stop when every track failed
static uint32_t skip_left;   // WAV header bytes still to read before the samples
static uint32_t data_left;   // sample bytes of the track still to read
static uint32_t track_bytes; // sample bytes of the track put in the ring so far
static uint8_t header[WAV_HEADER];
static uint8_t header_len;
static entry_t cur;
static uint8_t started; // tracks whose WAV header was accepted (wraps)
static uint16_t discard; // bytes to drop after re-opening the read in the middle of a sector

static uint32_t le32(const uint8_t *p) {
  return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint16_t le16(const uint8_t *p) {
  return (uint16_t)(p[0] | (p[1] << 8));
}

// Same CRC as Python's zlib.crc32
static uint32_t crc32_update(uint32_t crc, const uint8_t *p, uint16_t n) {
  while (n--) {
    crc ^= *p++;
    for (uint8_t b = 0; b < 8; b++) {
      crc = (crc >> 1) ^ (0xEDB88320UL & (uint32_t)-(int32_t)(crc & 1));
    }
  }
  return crc;
}

static uint16_t ring_used(void) {
  return (uint16_t)(ring_head - ring_tail) & RING_MASK;
}

static void print_time(uint32_t ms, void (*print)(const char *), void (*udec)(uint16_t)) {
  uint16_t s = (uint16_t)(ms / 1000);
  udec(s / 60);
  print(s % 60 < 10 ? ":0" : ":");
  udec(s % 60);
}

static sd_error_t read_entry(uint8_t index, entry_t *e) {
  uint16_t offset = (uint16_t)index * entry_size;
  sd_error_t err = sd_read_block(1 + offset / 512, sector);
  if (err != SD_OK) {
    return err;
  }
  const uint8_t *p = &sector[offset % 512];
  e->lba = le32(p);
  e->data_offset = le32(p + 8);
  e->data_size = le32(p + 12);
  e->duration_ms = le32(p + 16);
  memcpy(e->title, p + 20, TITLE_LEN); // version 1: the 44-byte name, cut to fit
  if (entry_size == 64) {
    e->artist[0] = 0;
  } else {
    memcpy(e->artist, p + 20 + TITLE_LEN, ARTIST_LEN);
  }
  e->title[TITLE_LEN - 1] = 0;
  e->artist[ARTIST_LEN - 1] = 0;
  return SD_OK;
}

static void queue_track(const char *what) {
  uart_queue(what);
  uart_queue_udec(track + 1);
  uart_queue_P(PSTR("/"));
  uart_queue_udec(count);
  uart_queue_P(PSTR(": "));
  if (cur.artist[0]) {
    uart_queue(cur.artist);
    uart_queue_P(PSTR(" - "));
  }
  uart_queue(cur.title);
  uart_queue_P(PSTR(" ("));
  print_time(cur.duration_ms, uart_queue, uart_queue_udec);
  uart_queue_P(PSTR(")\r\n"));
}

static void fail_track(const char *why) {
  sd_stream_stop();
  uart_queue_P(PSTR("sd: track "));
  uart_queue_udec(track + 1);
  uart_queue_P(PSTR(" skipped: "));
  uart_queue(why);
  uart_queue_P(PSTR("\r\n"));
  uint8_t csd[16];
  if (++failures >= count || sd_read_csd(csd) != SD_OK) { // no answer: the card is gone, no use trying the others
    state = STATE_DEAD;
    uart_queue_P(PSTR("sd: no playable track, SD playback stopped\r\n"));
    return;
  }
  track = (uint8_t)((track + 1) % count);
  state = STATE_START;
}

/* Boot benchmark: 64 KB read with CMD18 the way player_service() reads it (64-byte chunks, the
 * I2S ISR running), timed with Timer2 (/1024 = 64 us ticks). Playback needs 83.3 kB/s.
 * "polls" = calls that found no data yet (card preparing the next block, 8 bytes clocked each). */
static void benchmark(uint32_t lba) {
  uint8_t buf[CHUNK];
  uint16_t overflows = 0;
  uint32_t bytes = 0;
  uint32_t polls = 0;

  TCCR2A = 0;
  TCCR2B = _BV(CS22) | _BV(CS21) | _BV(CS20);
  TCNT2 = 0;
  TIFR2 = _BV(TOV2);
  if (sd_stream_start(lba) != SD_OK) {
    uart_print_P(PSTR("  benchmark: CMD18 refused\r\n"));
    return;
  }
  while (bytes < 128UL * 512) {
    int16_t n = sd_stream_read(buf, CHUNK);
    if (n < 0) {
      uart_print_P(PSTR("  benchmark: read error\r\n"));
      break;
    }
    if (n == 0) {
      polls++;
    }
    bytes += (uint16_t)n;
    if (TIFR2 & _BV(TOV2)) {
      TIFR2 = _BV(TOV2);
      overflows++;
    }
  }
  uint32_t ticks = ((uint32_t)overflows << 8) | TCNT2;
  TCCR2B = 0;
  sd_stream_stop();
  uint32_t us = ticks * 64;
  uart_print_P(PSTR("  SD read speed: "));
  uart_print_udec((uint16_t)(us ? bytes * 1000UL / us : 0));
  uart_print_P(PSTR(" kB/s (playback needs 83), "));
  uart_print_udec((uint16_t)(bytes / 1024));
  uart_print_P(PSTR(" KB in "));
  uart_print_udec((uint16_t)(us / 1000));
  uart_print_P(PSTR(" ms, waiting polls per block "));
  uart_print_udec((uint16_t)(polls / (bytes / 512 ? bytes / 512 : 1)));
  uart_print_P(PSTR(" (8 SPI bytes each), SPCR 0x"));
  uart_print_hex8(SPCR);
  uart_print_P(PSTR(" SPSR 0x"));
  uart_print_hex8(SPSR);
  uart_print_P(PSTR("\r\n"));
}

uint8_t player_init(void) {
  count = 0;
  state = STATE_IDLE;
  uart_print_P(PSTR("\r\n--- SD playlist ---\r\n"));
  if (sd_init() != SD_OK) {
    uart_print_P(PSTR("  no card\r\n"));
    return 0;
  }
  if (sd_read_block(0, sector) != SD_OK) {
    uart_print_P(PSTR("  sector 0 read error\r\n"));
    return 0;
  }
  if (memcmp(sector, "BRNRDSD1", 8) != 0) {
    uart_print_P(PSTR("  no bonus_pcb directory on the card (write it with tools/sdcard.py)\r\n"));
    return 0;
  }
  uint16_t version = le16(&sector[8]);
  uint16_t n = le16(&sector[10]);
  uint32_t rate = le32(&sector[12]);
  uint16_t dir_sectors = le16(&sector[16]);
  total_sectors = le32(&sector[20]);
  uint32_t crc_expected = le32(&sector[24]);
  entry_size = version == 1 ? 64 : 128;
  if ((version != 1 && version != 2) || dir_sectors != DIR_SECTORS || n == 0 || n > 255 ||
      (uint32_t)n * entry_size > (DIR_SECTORS - 1) * 512UL) {
    uart_print_P(PSTR("  unsupported directory (version / size / track count)\r\n"));
    return 0;
  }
  if (rate != WAV_RATE) {
    uart_print_P(PSTR("  card made for another sample rate: "));
    uart_print_udec((uint16_t)rate);
    uart_print_P(PSTR(" Hz\r\n"));
    return 0;
  }
  uint32_t crc = 0xFFFFFFFFUL;
  uint16_t left = n * entry_size;
  for (uint8_t s = 1; left; s++) {
    if (sd_read_block(s, sector) != SD_OK) {
      uart_print_P(PSTR("  directory read error\r\n"));
      return 0;
    }
    uint16_t len = left < 512 ? left : 512;
    crc = crc32_update(crc, sector, len);
    left -= len;
  }
  if ((crc ^ 0xFFFFFFFFUL) != crc_expected) {
    uart_print_P(PSTR("  directory CRC mismatch (card damaged or half written)\r\n"));
    return 0;
  }
  count = (uint8_t)n;
  for (uint8_t i = 0; i < count; i++) {
    entry_t e;
    if (i == 16) {
      uart_print_P(PSTR("  ...\r\n"));
      break;
    }
    if (read_entry(i, &e) != SD_OK) {
      break;
    }
    uart_print_P(PSTR("  "));
    uart_print_udec(i + 1);
    uart_print_P(PSTR(". "));
    if (e.artist[0]) {
      uart_print(e.artist);
      uart_print_P(PSTR(" - "));
    }
    uart_print(e.title);
    uart_print_P(PSTR(" ("));
    print_time(e.duration_ms, uart_print, uart_print_udec);
    uart_print_P(PSTR(")\r\n"));
  }
  uart_print_P(PSTR("  "));
  uart_print_udec(count);
  uart_print_P(PSTR(" tracks\r\n"));
  entry_t first;
  if (UART_CONSOLE && read_entry(0, &first) == SD_OK) {
    benchmark(first.lba); // only prints a line, and blocks the I2S ring ~150 ms
  }
  track = 0;
  failures = 0;
  paused = 0; // a card put in plays, like a CD
  state = STATE_START;
  return count;
}

// Header of the track just read: must be what the board plays
static uint8_t header_ok(void) {
  return memcmp(header, "RIFF", 4) == 0 && memcmp(&header[8], "WAVEfmt ", 8) == 0 &&
         le16(&header[20]) == 1 &&                // PCM
         le16(&header[22]) == 1 &&                // mono
         le32(&header[24]) == WAV_RATE &&         // rate
         le16(&header[34]) == 16 &&               // 16-bit
         (cur.data_offset != WAV_HEADER || memcmp(&header[36], "data", 4) == 0);
}

static void start_track(void) {
  sd_error_t err = read_entry(track, &cur);
  if (err != SD_OK) {
    fail_track("directory read error");
    return;
  }
  uint32_t end = cur.lba + (cur.data_offset + cur.data_size + 511) / 512;
  if (cur.lba < DIR_SECTORS || end > total_sectors || cur.data_offset < WAV_HEADER || (cur.data_size & 1)) {
    fail_track("bad directory entry");
    return;
  }
  if (sd_stream_start(cur.lba) != SD_OK) {
    fail_track("read command refused");
    return;
  }
  skip_left = cur.data_offset;
  discard = 0;
  data_left = cur.data_size;
  track_bytes = 0;
  header_len = 0;
  state = STATE_PLAY;
  queue_track("sd: playing ");
}

static void end_track(void) {
  sd_stream_stop();
  failures = 0;
  track = (uint8_t)((track + 1) % count);
  state = STATE_START;
}

void player_service(void) {
  uint8_t buf[CHUNK];

  if (state == STATE_START) {
    start_track();
    return;
  }
  if (state != STATE_PLAY || paused) {
    return;
  }
  if (discard) { // resumed: the sector start was read already
    int16_t n = sd_stream_read(buf, discard < CHUNK ? (uint8_t)discard : CHUNK);
    if (n < 0) {
      fail_track("read error (card removed?)");
      return;
    }
    discard -= (uint16_t)n;
    return;
  }
  if (PLAYER_RING_SIZE - 1 - ring_used() < CHUNK) {
    return;
  }
  if (!skip_left) { // samples: straight from SPI into the ring, no copy
    uint16_t contiguous = PLAYER_RING_SIZE - ring_head;
    uint8_t max = contiguous < CHUNK ? (uint8_t)contiguous : CHUNK;
    if (data_left < max) {
      max = (uint8_t)data_left;
    }
    int16_t n = sd_stream_read(&ring[ring_head], max);
    if (n < 0) {
      fail_track("read error (card removed?)");
      return;
    }
    ring_head = (ring_head + (uint16_t)n) & RING_MASK;
    data_left -= (uint16_t)n;
    track_bytes += (uint16_t)n;
    if (ring_used() >= PRIME || !data_left) {
      primed = 1;
    }
    if (!data_left) {
      end_track();
    }
    return;
  }
  // first chunk of a track: the WAV header, then the first samples
  int16_t n = sd_stream_read(buf, CHUNK);
  if (n < 0) {
    fail_track("read error (card removed?)");
    return;
  }
  uint8_t i = 0;
  while (i < n && skip_left) { // WAV header: keep the first 44 bytes to check them
    if (header_len < WAV_HEADER) {
      header[header_len++] = buf[i];
    }
    i++;
    if (--skip_left == 0) {
      if (!header_ok()) {
        fail_track("not WAV PCM 16-bit mono at the board rate");
        return;
      }
      started++;
    }
  }
  while (i < n && data_left) {
    ring[ring_head] = buf[i++];
    ring_head = (ring_head + 1) & RING_MASK;
    data_left--;
    track_bytes++;
  }
  if (ring_used() >= PRIME || (!data_left && !skip_left)) {
    primed = 1;
  }
  if (!data_left && !skip_left) {
    end_track();
  }
}

uint8_t player_next(int16_t *sample) {
  if (paused || state == STATE_IDLE || !primed) {
    return 0;
  }
  if (ring_used() < 2) {
    if (state == STATE_PLAY) {
      starved = 1;
    }
    return 0;
  }
  uint8_t lo = ring[ring_tail];
  uint8_t hi = ring[(ring_tail + 1) & RING_MASK];
  ring_tail = (ring_tail + 2) & RING_MASK;
  *sample = (int16_t)(((uint16_t)hi << 8) | lo);
  return 1;
}

uint8_t player_produce(uint8_t max) {
  if (paused || state == STATE_IDLE || !primed) {
    return 0;
  }
  uint16_t avail = ring_used() / 2;
  uint8_t n = avail < max ? (uint8_t)avail : max;
  if (n < max && state == STATE_PLAY) {
    starved = 1;
  }
  if (n) {
    i2s_write_mono_le(ring, &ring_tail, RING_MASK, n);
  }
  return n;
}

static void flush(void) {
  sd_stream_stop();
  discard = 0;
  ring_tail = ring_head; // drop what is buffered: the change is immediate
  primed = 0;
}

void player_skip(int8_t delta) {
  if (!count || state == STATE_DEAD) {
    return;
  }
  flush();
  uart_queue_P(delta > 0 ? PSTR("sd: next track\r\n") : PSTR("sd: previous track\r\n"));
  track = (uint8_t)((track + count + delta) % count);
  failures = 0;
  paused = 0;
  state = STATE_START;
}

// Jump to a track (0-based), ignored if out of range
void player_goto(uint8_t index) {
  if (index >= count || state == STATE_DEAD) {
    return;
  }
  flush();
  track = index;
  failures = 0;
  paused = 0;
  state = STATE_START;
}

/* Paused, the card read is closed so player_check_card() can see the card
 * go, like an ejected CD. Resuming re-opens it where it was in the file. */
static void resume_read(void) {
  uint32_t pos = cur.data_offset - skip_left + track_bytes; // file bytes read so far
  if (sd_stream_start(cur.lba + pos / 512) != SD_OK) {
    fail_track("read command refused (card removed?)");
    return;
  }
  discard = (uint16_t)(pos % 512);
}

void player_toggle_pause(void) {
  paused = !paused;
  if (state == STATE_PLAY) {
    if (paused) {
      sd_stream_stop();
    } else {
      resume_read();
    }
  }
  uart_queue_P(paused ? PSTR("sd: paused\r\n") : PSTR("sd: resumed\r\n"));
}

// Once per second: paused, nothing reads the card, check it is still there
void player_check_card(void) {
  uint8_t csd[16];
  if (paused && (state == STATE_PLAY || state == STATE_START) && sd_read_csd(csd) != SD_OK) {
    flush();
    state = STATE_DEAD;
    uart_queue_P(PSTR("sd: card removed\r\n"));
  }
}

void player_stop(void) {
  flush();
  if (state != STATE_DEAD) {
    state = STATE_IDLE;
  }
}

void player_restart(void) {
  if (count && state != STATE_DEAD) {
    flush();
    paused = 0;
    state = STATE_START;
  }
}

uint8_t player_playable(void) {
  return count && state != STATE_DEAD;
}

uint8_t player_count(void) {
  return count;
}

uint8_t player_track(void) {
  return track;
}

uint16_t player_seconds(void) {
  uint32_t played = track_bytes > ring_used() ? track_bytes - ring_used() : 0;
  return (uint16_t)(played / 2 / I2S_SAMPLE_RATE);
}

uint8_t player_started(void) {
  return started;
}

void player_info(const char **title, const char **artist, uint32_t *duration_ms) {
  *title = cur.title;
  *artist = cur.artist;
  *duration_ms = cur.duration_ms;
}

uint8_t player_paused(void) {
  return paused;
}

uint16_t player_fill(void) {
  return ring_used();
}

uint8_t player_take_starved(void) {
  uint8_t s = starved;
  starved = 0;
  return s;
}

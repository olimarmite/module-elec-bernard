#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"
#include "i2c.h"
#include "i2s.h"
#include "i2s_probe.h"
#include "link.h"
#include "player.h"
#include "tas5805m.h"
#include "tas5805m_regs.h"
#include "sd.h"
#include "stream.h"
#include "tone.h"
#include "uart.h"

#ifndef AUDIO_STREAM
#define AUDIO_STREAM 1 // 1 = audio from the PC over the UART, 0 = test tone
#endif

#ifndef LINK_MAIN
#define LINK_MAIN 0 // 1 = plays the SD card, a media source for the main board (link.h)
#endif

#ifndef TONE_HZ
#define TONE_HZ 440 // 0 = silence
#endif

#ifndef SWEEP
#define SWEEP 0 // 1 = step through sweep_hz[], SWEEP_SECONDS each
#endif
#define SWEEP_SECONDS 2

static const uint16_t sweep_hz[] = { 100, 200, 440, 1000, 2000, 4000, 8000 };
#define SWEEP_STEPS (sizeof(sweep_hz) / sizeof(sweep_hz[0]))

static void print_err(const char *label, i2c_error_t err) {
  uart_print(label);
  uart_print_P(err == I2C_ERROR_OK ? PSTR(" -> OK\r\n") : PSTR(" -> I2C error 0x"));
  if (err != I2C_ERROR_OK) {
    uart_print_hex8((uint8_t)err);
    uart_print_P(PSTR("\r\n"));
  }
}

static uint8_t print_reg(const char *label, uint8_t reg) {
  uint8_t value = 0;
  i2c_error_t err = tas5805m_read_reg(reg, &value);

  uart_print_P(PSTR("  "));
  uart_print(label);
  uart_print_P(PSTR(" (0x"));
  uart_print_hex8(reg);
  uart_print_P(PSTR(") = "));
  if (err == I2C_ERROR_OK) {
    uart_print_P(PSTR("0x"));
    uart_print_hex8(value);
  } else {
    uart_print_P(PSTR("read error 0x"));
    uart_print_hex8((uint8_t)err);
  }
  uart_print_P(PSTR("\r\n"));
  return value;
}

// Signed half-dB value as "+4.5dB" (blocking, boot log)
static void print_half_db(int16_t half_db) {
  uint16_t mag = (uint16_t)(half_db < 0 ? -half_db : half_db);
  uart_print_P(half_db < 0 ? PSTR("-") : PSTR("+"));
  uart_print_udec(mag / 2);
  uart_print_P(mag & 1 ? PSTR(".5dB") : PSTR(".0dB"));
}

static void print_clock_status(void) {
  uart_print_P(PSTR("\r\n--- clock / state ---\r\n"));
  uint8_t fs_mon = print_reg("FS_MON       ", TAS5805M_REG_FS_MON);
  uint8_t bck_mon = print_reg("BCK_MON      ", TAS5805M_REG_BCK_MON);
  uint8_t clkdet = print_reg("CLKDET_STATUS", TAS5805M_REG_CLKDET_STATUS);
  print_reg("POWER_STATE  ", TAS5805M_REG_POWER_STATE);
  print_reg("DIG_VOL_CTRL ", TAS5805M_REG_DIG_VOL_CTRL); // 0x30 = 0dB, +0.5dB quieter per step
  print_reg("AGAIN        ", TAS5805M_REG_AGAIN);
  print_reg("SIG_CH_CTRL  ", TAS5805M_REG_SIG_CH_CTRL); // 0x00 = auto detect
  uart_print_P(PSTR("  DSP: box "));
  uart_print_udec(tas5805m_box_ml());
  uart_print_P(PSTR(" mL (0 = free air), high-pass "));
  uart_print_udec(tas5805m_highpass_hz());
  uart_print_P(PSTR(" Hz order "));
  uart_print_udec(tas5805m_highpass_order());
  uart_print_P(PSTR(", Linkwitz to "));
  uart_print_udec(tas5805m_linkwitz_hz());
  uart_print_P(PSTR(" Hz, low-pass "));
  uart_print_udec(tas5805m_lowpass_hz());
  uart_print_P(PSTR(" Hz (0 = off)\r\n  bass shelf "));
  print_half_db(tas5805m_loudness_x2());
  uart_print_P(PSTR(" at this volume\r\n"));

  uart_print_P(PSTR("  BCK per frame = "));
  uart_print_dec((int16_t)((((uint16_t)fs_mon & 0x30) << 4) | bck_mon));
  uart_print_P(PSTR(" (expect 32), fs code = 0x"));
  uart_print_hex8(fs_mon & TAS5805M_FS_MON_FS_MASK);
  uart_print_P(PSTR(" (0 = fs error, 6 = 32k, 9 = 48k)\r\n"));
  uart_print_P((clkdet & TAS5805M_CLKDET_PLL_LOCKED) ? PSTR("  PLL locked") : PSTR("  PLL NOT locked"));
  if (clkdet & TAS5805M_CLKDET_FS_ERR) uart_print_P(PSTR(", fs error"));
  if (clkdet & TAS5805M_CLKDET_BCK_INVALID) uart_print_P(PSTR(", BCK invalid"));
  if (clkdet & TAS5805M_CLKDET_BCK_MISSING) uart_print_P(PSTR(", BCK missing"));
  uart_print_P(PSTR("\r\n"));
}

// Reads the 4 EQ biquads back from the DSP and compares them with what was written
static void print_dsp_check(void) {
  uart_print_P(PSTR("\r\n--- DSP readback (filters + cone protection) ---\r\n"));
  uint8_t all_ok = 1;
  for (uint8_t i = 0; i < 4; i++) {
    uint8_t diff = 0;
    i2c_error_t err = tas5805m_verify_biquad(i, &diff, 0);
    uart_print_P(PSTR("  BQ"));
    uart_print_udec(i + 1);
    uart_print_P(i < 3 ? PSTR(" (fixed EQ)   ") : PSTR(" (bass shelf) "));
    if (err != I2C_ERROR_OK) {
      uart_print_P(PSTR("read error 0x"));
      uart_print_hex8((uint8_t)err);
      all_ok = 0;
    } else if (diff) {
      uart_print_P(PSTR("MISMATCH, "));
      uart_print_udec(diff);
      uart_print_P(PSTR(" bytes differ"));
      all_ok = 0;
    } else {
      uart_print_P(PSTR("ok, 20/20 bytes match"));
    }
    uart_print_P(PSTR("\r\n"));
  }
  uart_print_P(all_ok ? PSTR("  -> DSP verified\r\n") : PSTR("  -> DSP CHECK FAILED\r\n"));
}

static void print_faults(void) {
  tas5805m_faults_t faults;
  i2c_error_t err = tas5805m_read_faults(&faults);

  uart_print_P(PSTR("\r\n--- faults ---\r\n"));
  if (err != I2C_ERROR_OK) {
    print_err("read faults", err);
    return;
  }
  uart_print_P(PSTR("  CHAN 0x"));
  uart_print_hex8(faults.chan_fault);
  uart_print_P(PSTR("  GLOBAL1 0x"));
  uart_print_hex8(faults.global_fault1);
  uart_print_P(PSTR("  GLOBAL2 0x"));
  uart_print_hex8(faults.global_fault2);
  uart_print_P(PSTR("  OT_WARN 0x"));
  uart_print_hex8(faults.ot_warning);
  uart_print_P(tas5805m_fault_present(&faults) ? PSTR("  -> FAULT\r\n") : PSTR("  -> clean\r\n"));
  if (faults.global_fault1 & TAS5805M_FAULT1_CLK) uart_print_P(PSTR("  clock fault\r\n"));
  if (faults.global_fault1 & TAS5805M_FAULT1_PVDD_UV) uart_print_P(PSTR("  PVDD undervoltage\r\n"));
  if (faults.global_fault1 & TAS5805M_FAULT1_PVDD_OV) uart_print_P(PSTR("  PVDD overvoltage\r\n"));
}

static void calibrate_i2s(void) {
  uart_print_P(PSTR("\r\n--- I2S LRCLK alignment (software probe) ---\r\n"));
  int16_t error = i2s_probe_calibrate();
  if (error == I2S_PROBE_ERROR_NO_DATA) {
    uart_print_P(PSTR("  no SDIN activity seen on PD3, USART1 not running?\r\n"));
    return;
  }
  uart_print_P(PSTR("  LRCLK edge vs left MSB: "));
  uart_print_dec(error);
  uart_print_P(PSTR(" cycles (tolerance +-"));
  uart_print_dec(I2S_BIT_CYCLES / 2);
  uart_print_P(PSTR(")\r\n"));
  i2s_probe_measure(); // fresh capture to show
  i2s_probe_print();
}

/* Re-run the whole amp bring-up while I2S keeps running (blocks ~60ms,
 * the ring plays silence meanwhile). */
static i2c_error_t amp_recover(void) {
  i2s_fill(0, 0);
  tas5805m_power_up(); // PDN pulse: clean restart whatever state it is in
  i2c_error_t err = tas5805m_probe();
  if (err == I2C_ERROR_OK) {
    err = tas5805m_init();
  }
  i2s_resync();
  return err;
}

static void queue_err(const char *label, i2c_error_t err) {
  uart_queue(label);
  uart_queue_P(PSTR(" -> 0x"));
  uart_queue_hex8((uint8_t)err);
  uart_queue_P(PSTR("\r\n"));
}

/* Set on an over-current / DC / over-temperature fault: something is wrong
 * on the output (short, damaged speaker, overheating). The output stays off
 * (HiZ) until the board is reset, never re-armed automatically. */
static uint8_t speaker_fault;

/* Faults while not in Play. Clock and PVDD faults are harmless for the
 * speaker: clear them and let the chip retry. Output faults latch off. */
static void handle_fault(uint8_t *fault1) {
  uint8_t chan = 0;
  uint8_t fault2 = 0;

  tas5805m_read_reg(TAS5805M_REG_CHAN_FAULT, &chan);
  tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT1, fault1);
  tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT2, &fault2);
  if (chan || (fault2 & TAS5805M_FAULT2_OTSD)) {
    speaker_fault = 1;
    tas5805m_write_reg(TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ); // keep it off
    uart_queue_P(PSTR("SPEAKER FAULT chan=0x"));
    uart_queue_hex8(chan);
    uart_queue_P(PSTR(" fault2=0x"));
    uart_queue_hex8(fault2);
    uart_queue_P(PSTR(": output off, check wiring/speaker, reset to retry\r\n"));
    return;
  }
  tas5805m_clear_faults();
}

/* Once per second. The amp loses its registers when PVDD drops (it does
 * not answer I2C without PVDD), so:
 *   no I2C answer           -> lost, probe every second, full re-init when back
 *   DEVICE_CTRL_2 not Play  -> registers were reset, full re-init
 *   POWER_STATE not Play    -> fault: clock/PVDD cleared, output faults latch off
 * Normal case is 2 register reads (~0.9ms, the ring holds 1.5ms). */
static uint8_t amp_watchdog(uint8_t *amp_up, uint8_t *state, uint8_t *fault1) {
  uint8_t ctrl2 = 0;

  if (speaker_fault) {
    return 0; // latched off: no re-init, no fault clear
  }

  if (!*amp_up) {
    if (tas5805m_probe() != I2C_ERROR_OK) {
      return 0;
    }
    uart_queue_P(PSTR("amp answers again, re-init\r\n"));
    i2c_error_t err = amp_recover();
    queue_err("re-init", err);
    *amp_up = (err == I2C_ERROR_OK);
    return 1;
  }

  i2c_error_t err = tas5805m_read_reg(TAS5805M_REG_POWER_STATE, state);
  if (err == I2C_ERROR_OK) {
    err = tas5805m_read_reg(TAS5805M_REG_DEVICE_CTRL_2, &ctrl2);
  }
  if (err != I2C_ERROR_OK) {
    *state = 0xEE;
    *amp_up = 0;
    queue_err("amp lost (no I2C answer, PVDD?)", err);
    return 1;
  }
  if ((ctrl2 & (TAS5805M_STATE_MASK | TAS5805M_DIS_DSP_BIT)) != TAS5805M_STATE_PLAY) {
    uart_queue_P(PSTR("amp registers reset (ctrl2=0x"));
    uart_queue_hex8(ctrl2);
    uart_queue_P(PSTR("), re-init\r\n"));
    err = amp_recover();
    queue_err("re-init", err);
    *amp_up = (err == I2C_ERROR_OK);
    return 1;
  }
  if (*state != TAS5805M_STATE_PLAY) {
    handle_fault(fault1);
    return 1;
  }
  *fault1 = 0x00; // in Play: no need to spend I2C time on it
  return 0;
}

/* With AUDIO_STREAM the board plays the SD card when it holds a playlist
 * (tools/sdcard.py), else the PC stream. A PC stream starting while the
 * SD plays takes over; 3 s after it stops the SD card plays again. */
typedef enum { SOURCE_PC, SOURCE_SD } source_t;
static source_t source = SOURCE_PC;

static int16_t next_sample(void) {
  int16_t sample = 0;

  if (LINK_MAIN || (AUDIO_STREAM && source == SOURCE_SD)) {
    player_next(&sample); // stays 0 while paused or between tracks
  } else if (AUDIO_STREAM) {
    stream_next(&sample); // stays 0 while prebuffering or starved
  } else {
    sample = tone_next();
  }
  return sample;
}

/* Fill every free frame of the I2S ring. Called at each loop turn and
 * again right after anything slow (I2C, amp recovery), before the next
 * slow step: the ring only holds ~1.5ms. Returns the frames written. */
static uint8_t produce(void) {
  uint8_t done = 0;
  uint8_t todo;

  /* Two passes: the second tops up what the ISR ate meanwhile. Never "until
   * full": with nothing from the card, one frame of silence through
   * next_sample() takes longer than the ISR needs to send one (40% of the
   * CPU is the I2S ISR), the ring would never fill and the loop never end. */
  for (uint8_t pass = 0; pass < 2 && (todo = i2s_free_frames()) != 0; pass++) {
    done += todo;
    if (LINK_MAIN || (AUDIO_STREAM && source == SOURCE_SD)) {
      todo -= player_produce(todo); // bulk copy, silence for what the card has not delivered
    }
    while (todo--) {
      int16_t sample = next_sample();
      i2s_write_frame(sample, sample); // mono: PBTL only reads the left slot
    }
  }
  return done;
}

// Signed half-dB value as "+4.5dB"
static void queue_half_db(int16_t half_db) {
  uint16_t mag = (uint16_t)(half_db < 0 ? -half_db : half_db);
  uart_queue_P(half_db < 0 ? PSTR("-") : PSTR("+"));
  uart_queue_udec(mag / 2);
  uart_queue_P(mag & 1 ? PSTR(".5dB") : PSTR(".0dB"));
}

// "volume -8.5dB" (raw 0x30 = 0dB, 0.5dB per step, 0xFF = mute)
static void queue_volume(uint8_t raw) {
  uart_queue_P(PSTR("volume "));
  if (raw == TAS5805M_VOLUME_MUTE) {
    uart_queue_P(PSTR("mute\r\n"));
    return;
  }
  queue_half_db((int16_t)TAS5805M_VOLUME_0DB - raw);
  uart_queue_P(PSTR(", bass shelf "));
  queue_half_db(tas5805m_loudness_x2());
  uart_queue_P(PSTR("\r\n"));
}

static void produce_idle(void) {
  produce();
}

/* Bass shelf + volume writes, then the shelf is read back from the DSP.
 * Several I2C transactions (~3ms in all at 400kHz, the ring holds 1.5ms):
 * the ring is topped up between them. */
static void set_volume(uint8_t v, uint8_t amp_up) {
  uint8_t diff = 0;
  i2c_error_t err = I2C_ERROR_OK;
  if (amp_up) {
    tas5805m_set_volume((uint8_t)v, produce_idle); // clamped to the speaker cap
    err = tas5805m_verify_biquad(3, &diff, produce_idle); // read the cone protection back from the DSP
  } else {
    tas5805m_keep_volume(v); // no PVDD: applied when the amp comes back
  }
  queue_volume(tas5805m_volume());
  if (amp_up) {
    if (err != I2C_ERROR_OK) {
      queue_err("  bass shelf readback", err);
    } else {
      uart_queue_P(diff ? PSTR("  bass shelf readback MISMATCH\r\n") : PSTR("  bass shelf readback ok\r\n"));
    }
  }
}

// Volume command from the PC stream
static void apply_volume(uint8_t amp_up) {
  int16_t v = stream_take_volume();
  if (v >= 0) {
    set_volume((uint8_t)v, amp_up);
  }
}

static void print_keys(void) {
  uart_queue_P(PSTR("keys: n next, p previous, 1-9 track, space pause, + louder, - quieter, m mute, h help\r\n"));
}

/* Console keys while the SD card plays (picocom -b 500000 /dev/ttyUSB0).
 * Volume steps are 1 dB, clamped to the speaker cap by the driver. */
static void sd_key(uint8_t key, uint8_t amp_up) {
  static uint8_t before_mute = TAS_VOLUME_INIT;
  uint8_t v = tas5805m_volume();

  switch (key) {
  case 'n': player_skip(1); break;
  case 'p': player_skip(-1); break;
  case ' ': player_toggle_pause(); break;
  case '+':
  case '=': set_volume(v == TAS5805M_VOLUME_MUTE ? before_mute : (uint8_t)(v >= 2 ? v - 2 : 0), amp_up); break;
  case '-':
    if (v != TAS5805M_VOLUME_MUTE) {
      set_volume(v >= 0xFC ? 0xFE : (uint8_t)(v + 2), amp_up);
    }
    break;
  case 'm':
    if (v == TAS5805M_VOLUME_MUTE) {
      set_volume(before_mute, amp_up);
    } else {
      before_mute = v;
      set_volume(TAS5805M_VOLUME_MUTE, amp_up);
    }
    break;
  case 'h':
  case '?': print_keys(); break;
  default:
    if (key >= '1' && key <= '9') {
      player_goto((uint8_t)(key - '1'));
    }
    break;
  }
}

/* While the SD plays, UART RX bytes are either keys typed in a terminal
 * (a few bytes, then nothing) or the start of a PC stream (stream.py sends
 * up to a full buffer at once). >= TAKEOVER_BYTES pending = a stream: it
 * takes over. Fewer bytes, unchanged for KEY_QUIET_FRAMES = keys. */
#define TAKEOVER_BYTES   32
#define KEY_QUIET_FRAMES 400 // ~10 ms

static void sd_console(uint8_t produced, uint8_t amp_up) {
  static uint16_t last_fill;
  static uint16_t quiet;
  uint16_t fill = stream_fill();

  if (fill >= TAKEOVER_BYTES) {
    player_stop();
    stream_rearm(); // prebuffer from what already arrived
    source = SOURCE_PC;
    uart_queue_P(PSTR("PC stream: SD playback stopped, the PC plays\r\n"));
    last_fill = 0;
    quiet = 0;
    return;
  }
  if (fill != last_fill || fill == 0) {
    last_fill = fill;
    quiet = 0;
    return;
  }
  quiet += produced;
  if (quiet < KEY_QUIET_FRAMES) {
    return;
  }
  int16_t key;
  while ((key = stream_pop_byte()) >= 0) {
    sd_key((uint8_t)key, amp_up);
  }
  last_fill = 0;
  quiet = 0;
}

// Once per second: back to the SD card when the PC stream has stopped for 3 s
static void pc_idle_check(void) {
  static uint32_t last_received;
  static uint8_t idle_seconds;
  uint32_t received = stream_received();

  if (received != last_received || stream_playing()) {
    last_received = received;
    idle_seconds = 0;
    return;
  }
  if (++idle_seconds < 3) {
    return;
  }
  idle_seconds = 0;
  stream_discard();
  player_restart();
  source = SOURCE_SD;
  uart_queue_P(PSTR("no PC stream for 3 s: back to the SD card\r\n"));
}

/* Main board volume: its potentiometer, 0..255. 255 = the speaker cap,
 * 60 dB below it at 1, 0 = mute. The TAS volume is in 0.5 dB steps. */
static uint8_t volume_from_main(uint8_t v) {
  if (v == 0) {
    return TAS5805M_VOLUME_MUTE;
  }
  uint16_t raw = TAS_VOLUME_LOUDEST + (uint16_t)(255 - v) * 120 / 254;
  return raw > 0xFE ? 0xFE : (uint8_t)raw;
}

static void link_commands(uint8_t amp_up) {
  switch (link_take_command()) {
  case LINK_PLAY:
    if (player_paused()) {
      player_toggle_pause();
    }
    break;
  case LINK_PAUSE:
    if (!player_paused()) {
      player_toggle_pause();
    }
    break;
  case LINK_NEXT: player_skip(1); break;
  case LINK_PREV: player_skip(-1); break;
  }
  int16_t v = link_take_volume();
  if (v >= 0) {
    set_volume(volume_from_main((uint8_t)v), amp_up);
  }
}

/* Media update to the main: when a track starts or the pause changes, and
 * every second (force) for the position. Skipped while one is being sent. */
static void link_media(uint8_t force) {
  static uint8_t sent_started = 0xFF;
  static uint8_t sent_paused;
  static uint8_t sent_playable;
  const char *title;
  const char *artist;
  uint32_t duration_ms;

  if (!player_playable()) {
    if ((force || sent_playable) && !link_busy()) { // at once when the card goes, then every second
      sent_playable = 0;
      link_send_media(LINK_NO_MEDIA, "no SD card", "", 0, 0);
    }
    return;
  }
  sent_playable = 1;
  if (!force && player_started() == sent_started && player_paused() == sent_paused) {
    return;
  }
  if (link_busy()) {
    return; // try again on the next call
  }
  sent_started = player_started();
  sent_paused = player_paused();
  player_info(&title, &artist, &duration_ms);
  link_send_media(sent_paused ? LINK_PAUSED : LINK_PLAYING, title, artist,
                  player_seconds(), (uint16_t)(duration_ms / 1000));
}

/* Keep the ring full, everything else is non-blocking or short. */
static void audio_loop(uint8_t amp_up) {
  uint16_t frames = 0;
  uint8_t seconds = 0;
  uint8_t underruns = 0;
  uint8_t starved = 0;
  uint8_t sweep_step = 0;
  uint16_t tone_hz = SWEEP ? sweep_hz[0] : TONE_HZ;

  tone_init(tone_hz);
  if (AUDIO_STREAM) {
    stream_init();
    source = player_count() ? SOURCE_SD : SOURCE_PC;
  }
  if (LINK_MAIN) {
    link_init();
  }
  i2s_resync(); // the ring idled during boot
  sd_set_idle(produce_idle); // track changes block a few ms: keep the I2S ring fed
  board_watchdog_start();
  for (;;) {
    board_watchdog_feed();
    uint8_t produced = produce();
    frames += produced;
    if (LINK_MAIN) {
      player_service();
      frames += produce(); // a track change may have taken a while
      link_service();
      link_commands(amp_up);
      link_media(0);
    } else if (AUDIO_STREAM && source == SOURCE_SD) {
      player_service();
      frames += produce(); // a track change may have taken a while
      stream_service();    // counts the RX bytes, keeps the flow messages going
      sd_console(produced, amp_up);
      if (player_take_starved() && starved < 255) {
        starved++;
      }
    } else if (AUDIO_STREAM) {
      apply_volume(amp_up);
      stream_service();
      if (stream_take_starved() && starved < 255) {
        starved++;
      }
    }
    uart_service();
    if (i2s_take_underrun() && underruns < 255) {
      underruns++;
    }
    if (frames < I2S_SAMPLE_RATE) {
      continue;
    }
    frames -= I2S_SAMPLE_RATE;
    seconds++;

    uint8_t state = 0xEE;
    uint8_t fault1 = 0xEE;
    uint8_t recovered = amp_watchdog(&amp_up, &state, &fault1);
    frames += produce(); // top up before formatting the status line
    if (recovered) {
      i2s_take_underrun(); // recovery blocked the producer on purpose
    }
    if (LINK_MAIN) {
      player_check_card();
      if (!player_playable()) {
        player_init(); // card back in? (blocks while it reads the card, silence meanwhile)
        frames += produce();
      }
      link_tick();
      link_media(1);
      continue; // no console in this build
    }
    uart_queue_P(PSTR("t="));
    uart_queue_hex8(seconds);
    uart_queue_P(PSTR(" underruns="));
    uart_queue_hex8(underruns);
    uart_queue_P(PSTR(" state="));
    uart_queue_hex8(state);
    uart_queue_P(PSTR(" fault1="));
    uart_queue_hex8(fault1);
    if (AUDIO_STREAM && source == SOURCE_SD) {
      uint16_t pos = player_seconds();
      uart_queue_P(player_paused() ? PSTR(" sd PAUSED ") : PSTR(" sd "));
      uart_queue_udec(player_track() + 1);
      uart_queue_P(PSTR("/"));
      uart_queue_udec(player_count());
      uart_queue_P(PSTR(" "));
      uart_queue_udec(pos / 60);
      uart_queue_P(pos % 60 < 10 ? PSTR(":0") : PSTR(":"));
      uart_queue_udec(pos % 60);
      uart_queue_P(PSTR(" buf="));
      uart_queue_udec(player_fill());
      uart_queue_P(PSTR(" starved="));
      uart_queue_hex8(starved);
      stream_tick();
    } else if (AUDIO_STREAM) {
      uart_queue_P(stream_playing() ? PSTR(" pc play buf=") : PSTR(" pc wait buf="));
      uart_queue_udec(stream_fill());
      uart_queue_P(PSTR(" starved="));
      uart_queue_hex8(starved);
      stream_tick();
      if (player_count()) {
        pc_idle_check();
      }
    } else {
      uart_queue_P(PSTR(" f="));
      uart_queue_udec(tone_hz);
    }
    if (sd_spi_timeouts) {
      uart_queue_P(PSTR(" SD SPI timeouts="));
      uart_queue_hex8(sd_spi_timeouts);
    }
    if (speaker_fault) {
      uart_queue_P(PSTR(" SPEAKER FAULT, output off"));
    }
    uart_queue_P(tas5805m_fault_pin_active() ? PSTR(" FAULT pin LOW\r\n") : PSTR(" fault pin ok\r\n"));

    if (SWEEP && seconds % SWEEP_SECONDS == 0) {
      sweep_step = (uint8_t)((sweep_step + 1) % SWEEP_STEPS);
      tone_hz = sweep_hz[sweep_step];
      tone_init(tone_hz); // phase restarts at 0: a small click at each step
    }
  }
}

// Read-only SD check: init, identify. Writes nothing to the card.
static void print_sd_probe(void) {
  static const char *const types[] = { "none", "SDSC v1", "SDSC v2", "SDHC/SDXC" };
  static const char *const errors[] = { "ok", "no card (no answer to CMD0: inserted? wiring? 3.3V?)",
                                        "CMD8 echo wrong", "init timeout (ACMD41)", "command error",
                                        "data timeout", "data error token" };
  uint8_t reg[16];

  uart_print_P(PSTR("\r\n--- SD card (read only) ---\r\n"));
  sd_error_t err = sd_init();
  if (err != SD_OK) {
    uart_print_P(PSTR("  init failed: "));
    uart_print(errors[err]);
    uart_print_P(PSTR(", last R1 0x"));
    uart_print_hex8(sd_last_r1());
    uart_print_P(PSTR("\r\n"));
    return;
  }
  uart_print_P(PSTR("  type "));
  uart_print(types[sd_type()]);
  if (sd_read_csd(reg) == SD_OK) {
    uart_print_P(PSTR(", capacity "));
    uart_print_udec((uint16_t)sd_capacity_mb(reg)); // up to 65535 MB shown, enough to identify
    uart_print_P(PSTR(" MB"));
  }
  uart_print_P(PSTR("\r\n"));
  if (sd_read_cid(reg) == SD_OK) {
    uart_print_P(PSTR("  CID: manufacturer 0x"));
    uart_print_hex8(reg[0]);
    uart_print_P(PSTR(", OEM "));
    uart_putc((char)reg[1]);
    uart_putc((char)reg[2]);
    uart_print_P(PSTR(", product "));
    for (uint8_t i = 3; i < 8; i++) {
      uart_putc(reg[i] >= 0x20 && reg[i] < 0x7F ? (char)reg[i] : '.');
    }
    uart_print_P(PSTR("\r\n"));
  }
}

// MCUSR bits: why the board (re)started. Brown-out level from the extended fuse.
static void print_reset_cause(void) {
  uint8_t f = board_reset_flags();
  uart_print_P(PSTR("reset cause:"));
  if (f & _BV(PORF)) uart_print_P(PSTR(" power-on"));
  if (f & _BV(EXTRF)) uart_print_P(PSTR(" reset-pin"));
  if (f & _BV(BORF)) uart_print_P(PSTR(" BROWN-OUT (5V rail dipped)"));
  if (f & _BV(WDRF)) {
    // no watchdog in this firmware: Urboot starts the app with a watchdog reset after it ran,
    // i.e. after a reset-pin reset (DTR when a PC program opens the port, or the button)
    uart_print_P(PSTR(" reset-pin via bootloader (Urboot exits with a watchdog reset)"));
  }
  if (f & _BV(JTRF)) uart_print_P(PSTR(" jtag"));
  if (!(f & 0x1F)) uart_print_P(PSTR(" none flagged (software jump to 0 / crash?)"));
  uart_print_P(PSTR(" (MCUSR 0x"));
  uart_print_hex8(board_reset_mcusr());
  uart_print_P(PSTR(", bootloader r2 0x"));
  uart_print_hex8(board_reset_r2());
  uart_print_P(PSTR(")\r\nbrown-out detector: "));
  switch (board_extended_fuse() & 0x07) { // BODLEVEL[2:0], ATmega1284P
  case 0x04: uart_print_P(PSTR("4.3V")); break;
  case 0x05: uart_print_P(PSTR("2.7V")); break;
  case 0x06: uart_print_P(PSTR("1.8V")); break;
  case 0x07: uart_print_P(PSTR("off")); break;
  default: uart_print_P(PSTR("reserved")); break;
  }
  uart_print_P(PSTR("\r\n"));
}

int main(void) {
  board_init();
  uart_init();
  uart_print_P(PSTR("\r\n=== bonus_pcb TAS5805M beta ===\r\n"));
  print_reset_cause();
  uart_print_P(PSTR("fs = "));
  uart_print_udec((uint16_t)I2S_SAMPLE_RATE);
  uart_print_P(PSTR(" Hz (UBRR "));
  uart_print_dec(I2S_UBRR);
  if (AUDIO_STREAM) {
    uart_print_P(STREAM_ULAW ? PSTR("), source: UART stream mu-law mono\r\n") : PSTR("), source: UART stream s16le mono\r\n"));
  } else {
    uart_print_P(PSTR("), tone "));
    uart_print_dec(TONE_HZ);
    uart_print_P(PSTR(" Hz\r\n"));
  }

  tas5805m_gpio_init();
  i2c_init(I2C_BDIV);
  tas5805m_power_up();

  i2c_error_t err = tas5805m_probe();
  uint8_t amp_ok = (err == I2C_ERROR_OK);
  if (amp_ok) {
    uart_print_P(PSTR("amp found at 0x"));
    uart_print_hex8(tas5805m_address());
    uart_print_P(PSTR("\r\n"));
    print_reg("DIE_ID", TAS5805M_REG_DIE_ID);
  } else {
    print_err("amp not found at 0x2C / 0x2D (PVDD? PDN?)", err);
  }

  // Clocks first: the chip locks its PLL on SCLK before leaving HiZ
  i2s_init();
  sei();
  i2s_start();
  calibrate_i2s();
  i2s_fill(0, 0); // silence before Play (the probe pattern is full scale DC)

  if (amp_ok) {
    uart_print_P(PSTR("\r\n--- amp init ---\r\n"));
    print_err("tas5805m_init", tas5805m_init());
    print_clock_status();
    print_dsp_check();
    print_faults();
  }
  print_sd_probe();

  if (LINK_MAIN) {
    player_init();
  } else if (AUDIO_STREAM && player_init()) {
    uart_print_P(PSTR("\r\nplaying the SD card, a PC stream (tools/stream.py) takes over, status every second\r\n"));
    print_keys();
  } else if (AUDIO_STREAM) {
    uart_print_P(PSTR("\r\nwaiting for the PC stream (tools/stream.py), status every second\r\n"));
  } else {
    uart_print_P(SWEEP ? PSTR("\r\nsweep 100Hz..8kHz, 2s per step\r\n") : PSTR("\r\nplaying, status every second\r\n"));
  }
  audio_loop(amp_ok);
}

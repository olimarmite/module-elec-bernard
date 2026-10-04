#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"
#include "i2c.h"
#include "i2s.h"
#include "i2s_probe.h"
#include "tas5805m.h"
#include "tas5805m_regs.h"
#include "stream.h"
#include "tone.h"
#include "uart.h"

#ifndef AUDIO_STREAM
#define AUDIO_STREAM 1 // 1 = audio from the PC over the UART, 0 = test tone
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
  uart_print(err == I2C_ERROR_OK ? " -> OK\r\n" : " -> I2C error 0x");
  if (err != I2C_ERROR_OK) {
    uart_print_hex8((uint8_t)err);
    uart_print("\r\n");
  }
}

static uint8_t print_reg(const char *label, uint8_t reg) {
  uint8_t value = 0;
  i2c_error_t err = tas5805m_read_reg(reg, &value);

  uart_print("  ");
  uart_print(label);
  uart_print(" (0x");
  uart_print_hex8(reg);
  uart_print(") = ");
  if (err == I2C_ERROR_OK) {
    uart_print("0x");
    uart_print_hex8(value);
  } else {
    uart_print("read error 0x");
    uart_print_hex8((uint8_t)err);
  }
  uart_print("\r\n");
  return value;
}

static void print_clock_status(void) {
  uart_print("\r\n--- clock / state ---\r\n");
  uint8_t fs_mon = print_reg("FS_MON       ", TAS5805M_REG_FS_MON);
  uint8_t bck_mon = print_reg("BCK_MON      ", TAS5805M_REG_BCK_MON);
  uint8_t clkdet = print_reg("CLKDET_STATUS", TAS5805M_REG_CLKDET_STATUS);
  print_reg("POWER_STATE  ", TAS5805M_REG_POWER_STATE);
  print_reg("DIG_VOL_CTRL ", TAS5805M_REG_DIG_VOL_CTRL); // 0x30 = 0dB, +0.5dB quieter per step
  print_reg("AGAIN        ", TAS5805M_REG_AGAIN);
  print_reg("SIG_CH_CTRL  ", TAS5805M_REG_SIG_CH_CTRL); // 0x00 = auto detect
  uart_print("  DSP high-pass ");
  uart_print_udec(tas5805m_highpass_hz());
  uart_print(" Hz, order ");
  uart_print_udec(tas5805m_highpass_order());
  uart_print(", low-pass ");
  uart_print_udec(tas5805m_lowpass_hz());
  uart_print(" Hz order 2 (0 Hz = off)\r\n  loudness bass shelf +");
  uart_print_udec(tas5805m_loudness_x2() / 2);
  uart_print(tas5805m_loudness_x2() & 1 ? ".5" : ".0");
  uart_print(" dB at this volume\r\n");

  uart_print("  BCK per frame = ");
  uart_print_dec((int16_t)((((uint16_t)fs_mon & 0x30) << 4) | bck_mon));
  uart_print(" (expect 32), fs code = 0x");
  uart_print_hex8(fs_mon & TAS5805M_FS_MON_FS_MASK);
  uart_print(" (0 = fs error, 6 = 32k, 9 = 48k)\r\n");
  uart_print((clkdet & TAS5805M_CLKDET_PLL_LOCKED) ? "  PLL locked" : "  PLL NOT locked");
  if (clkdet & TAS5805M_CLKDET_FS_ERR) uart_print(", fs error");
  if (clkdet & TAS5805M_CLKDET_BCK_INVALID) uart_print(", BCK invalid");
  if (clkdet & TAS5805M_CLKDET_BCK_MISSING) uart_print(", BCK missing");
  uart_print("\r\n");
}

static void print_faults(void) {
  tas5805m_faults_t faults;
  i2c_error_t err = tas5805m_read_faults(&faults);

  uart_print("\r\n--- faults ---\r\n");
  if (err != I2C_ERROR_OK) {
    print_err("read faults", err);
    return;
  }
  uart_print("  CHAN 0x");
  uart_print_hex8(faults.chan_fault);
  uart_print("  GLOBAL1 0x");
  uart_print_hex8(faults.global_fault1);
  uart_print("  GLOBAL2 0x");
  uart_print_hex8(faults.global_fault2);
  uart_print("  OT_WARN 0x");
  uart_print_hex8(faults.ot_warning);
  uart_print(tas5805m_fault_present(&faults) ? "  -> FAULT\r\n" : "  -> clean\r\n");
  if (faults.global_fault1 & TAS5805M_FAULT1_CLK) uart_print("  clock fault\r\n");
  if (faults.global_fault1 & TAS5805M_FAULT1_PVDD_UV) uart_print("  PVDD undervoltage\r\n");
  if (faults.global_fault1 & TAS5805M_FAULT1_PVDD_OV) uart_print("  PVDD overvoltage\r\n");
}

static void calibrate_i2s(void) {
  uart_print("\r\n--- I2S LRCLK alignment (software probe) ---\r\n");
  int16_t error = i2s_probe_calibrate();
  if (error == I2S_PROBE_ERROR_NO_DATA) {
    uart_print("  no SDIN activity seen on PD3, USART1 not running?\r\n");
    return;
  }
  uart_print("  LRCLK edge vs left MSB: ");
  uart_print_dec(error);
  uart_print(" cycles (tolerance +-");
  uart_print_dec(I2S_BIT_CYCLES / 2);
  uart_print(")\r\n");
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
  uart_queue(" -> 0x");
  uart_queue_hex8((uint8_t)err);
  uart_queue("\r\n");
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
    uart_queue("SPEAKER FAULT chan=0x");
    uart_queue_hex8(chan);
    uart_queue(" fault2=0x");
    uart_queue_hex8(fault2);
    uart_queue(": output off, check wiring/speaker, reset to retry\r\n");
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
    uart_queue("amp answers again, re-init\r\n");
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
    uart_queue("amp registers reset (ctrl2=0x");
    uart_queue_hex8(ctrl2);
    uart_queue("), re-init\r\n");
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

static int16_t next_sample(void) {
  int16_t sample = 0;

  if (AUDIO_STREAM) {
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
  uint8_t todo = i2s_free_frames();
  uint8_t done = todo;

  while (todo--) {
    int16_t sample = next_sample();
    i2s_write_frame(sample, sample); // mono: PBTL only reads the left slot
  }
  return done;
}

// "volume -8.5dB" (raw 0x30 = 0dB, 0.5dB per step, 0xFF = mute)
static void queue_volume(uint8_t raw) {
  uart_queue("volume ");
  if (raw == TAS5805M_VOLUME_MUTE) {
    uart_queue("mute\r\n");
    return;
  }
  int16_t half_db = (int16_t)TAS5805M_VOLUME_0DB - raw;
  uint16_t mag = (uint16_t)(half_db < 0 ? -half_db : half_db);
  uint8_t bass = tas5805m_loudness_x2();
  uart_queue(half_db < 0 ? "-" : "+");
  uart_queue_udec(mag / 2);
  uart_queue(mag & 1 ? ".5dB" : ".0dB");
  uart_queue(", loudness bass +");
  uart_queue_udec(bass / 2);
  uart_queue(bass & 1 ? ".5dB\r\n" : ".0dB\r\n");
}

static void produce_idle(void) {
  produce();
}

/* Volume command from the PC stream. With the loudness biquad it is several
 * I2C transactions (~2ms in all at 400kHz, the ring holds 1.5ms): the ring
 * is topped up between them. */
static void apply_volume(uint8_t amp_up) {
  int16_t v = stream_take_volume();
  if (v < 0) {
    return;
  }
  if (amp_up) {
    tas5805m_set_volume((uint8_t)v, produce_idle); // clamped to the speaker cap
  }
  queue_volume(tas5805m_volume());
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
  }
  i2s_resync(); // the ring idled during boot
  for (;;) {
    frames += produce();
    if (AUDIO_STREAM) {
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
    uart_queue("t=");
    uart_queue_hex8(seconds);
    uart_queue(" underruns=");
    uart_queue_hex8(underruns);
    uart_queue(" state=");
    uart_queue_hex8(state);
    uart_queue(" fault1=");
    uart_queue_hex8(fault1);
    if (AUDIO_STREAM) {
      uart_queue(stream_playing() ? " play buf=" : " wait buf=");
      uart_queue_udec(stream_fill());
      uart_queue(" starved=");
      uart_queue_hex8(starved);
      stream_tick();
    } else {
      uart_queue(" f=");
      uart_queue_udec(tone_hz);
    }
    if (speaker_fault) {
      uart_queue(" SPEAKER FAULT, output off");
    }
    uart_queue(tas5805m_fault_pin_active() ? " FAULT pin LOW\r\n" : " fault pin ok\r\n");

    if (SWEEP && seconds % SWEEP_SECONDS == 0) {
      sweep_step = (uint8_t)((sweep_step + 1) % SWEEP_STEPS);
      tone_hz = sweep_hz[sweep_step];
      tone_init(tone_hz); // phase restarts at 0: a small click at each step
    }
  }
}

int main(void) {
  board_init();
  uart_init();
  uart_print("\r\n=== bonus_pcb TAS5805M beta ===\r\n");
  uart_print("fs = ");
  uart_print_udec((uint16_t)I2S_SAMPLE_RATE);
  uart_print(" Hz (UBRR ");
  uart_print_dec(I2S_UBRR);
  if (AUDIO_STREAM) {
    uart_print(STREAM_ULAW ? "), source: UART stream mu-law mono\r\n" : "), source: UART stream s16le mono\r\n");
  } else {
    uart_print("), tone ");
    uart_print_dec(TONE_HZ);
    uart_print(" Hz\r\n");
  }

  tas5805m_gpio_init();
  i2c_init(I2C_BDIV);
  tas5805m_power_up();

  i2c_error_t err = tas5805m_probe();
  uint8_t amp_ok = (err == I2C_ERROR_OK);
  if (amp_ok) {
    uart_print("amp found at 0x");
    uart_print_hex8(tas5805m_address());
    uart_print("\r\n");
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
    uart_print("\r\n--- amp init ---\r\n");
    print_err("tas5805m_init", tas5805m_init());
    print_clock_status();
    print_faults();
  }

  if (AUDIO_STREAM) {
    uart_print("\r\nwaiting for the PC stream (tools/stream.py), status every second\r\n");
  } else {
    uart_print(SWEEP ? "\r\nsweep 100Hz..8kHz, 2s per step\r\n" : "\r\nplaying, status every second\r\n");
  }
  audio_loop(amp_ok);
}

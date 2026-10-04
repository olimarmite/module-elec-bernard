#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"
#include "i2c.h"
#include "i2s.h"
#include "i2s_probe.h"
#include "tas5805m.h"
#include "tas5805m_regs.h"
#include "tone.h"
#include "uart.h"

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

/* Keep the ring full, everything else is non-blocking or short
 * (one I2C status read per second is ~0.8ms, the ring holds 1.5ms). */
static void audio_loop(uint8_t amp_ok) {
  uint16_t frames = 0;
  uint8_t seconds = 0;
  uint8_t underruns = 0;
  uint8_t fault_seen = 0;
  uint8_t sweep_step = 0;
  uint16_t tone_hz = SWEEP ? sweep_hz[0] : TONE_HZ;

  tone_init(tone_hz);
  i2s_resync(); // the ring idled during boot
  for (;;) {
    while (i2s_free_frames()) {
      int16_t sample = tone_next();
      i2s_write_frame(sample, sample); // mono: PBTL only reads the left slot
      frames++;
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
    uint8_t fault_pin = tas5805m_fault_pin_active();
    if (amp_ok) {
      tas5805m_read_reg(TAS5805M_REG_POWER_STATE, &state);
      tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT1, &fault1);
      if (fault_pin && !fault_seen) {
        tas5805m_clear_faults(); // latched faults: clear once, report if it comes back
      }
      fault_seen = fault_pin;
    }
    uart_queue("t=");
    uart_queue_hex8(seconds);
    uart_queue(" underruns=");
    uart_queue_hex8(underruns);
    uart_queue(" state=");
    uart_queue_hex8(state);
    uart_queue(" fault1=");
    uart_queue_hex8(fault1);
    uart_queue(" f=");
    uart_queue_udec(tone_hz);
    uart_queue(fault_pin ? " FAULT pin LOW\r\n" : " fault pin ok\r\n");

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
  uart_print("), tone ");
  uart_print_dec(TONE_HZ);
  uart_print(" Hz\r\n");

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

  uart_print(SWEEP ? "\r\nsweep 100Hz..8kHz, 2s per step\r\n" : "\r\nplaying, status every second\r\n");
  audio_loop(amp_ok);
}

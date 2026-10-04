#include "tas5805m.h"

#include <avr/io.h>
#include <util/delay.h>

#include "board.h"
#include "i2c.h"
#include "tas5805m_regs.h"

// Board is wired PBTL (both bridges paralleled, mono, left slot only)
#define TAS_DEVICE_CTRL_1_INIT TAS5805M_DEVICE_CTRL_1_PBTL

/* Speaker: 4 ohm, 3W max (PBTL minimum load is 4 ohm).
 * Hard cap, independent of PVDD: analog gain -15.5dB puts digital full
 * scale at 29.5V * 0.168 = 4.95V peak, and the digital volume is never
 * allowed above -3dB (raw 0x36): full scale sine = 3.5V peak = 1.5W,
 * worst case (full scale square / hard clipped music) = 3.1W.
 * DIG_VOL: 0x30 = 0dB, 0.5dB per step, lower = louder. */
#define TAS_AGAIN_INIT      TAS5805M_AGAIN_MIN
#define TAS_VOLUME_LOUDEST  0x36 // -3dB
#ifndef TAS_VOLUME_INIT
#define TAS_VOLUME_INIT     0x40 // -8dB: test tone (-10dBFS) = 0.6V peak = 45mW
#endif

#if TAS_VOLUME_INIT < TAS_VOLUME_LOUDEST
#error "TAS_VOLUME_INIT louder than TAS_VOLUME_LOUDEST (speaker cap)"
#endif

/* Sample rate detection. 0 = auto (default, works at fs 41.667k).
 * Else force this FS_MODE code, with a 32fs BCK ratio, and ignore the FS
 * error so the chip does not raise a clock fault for an odd rate.
 * Experimental: needed to try fs 35.714k (UBRR 6), rejected in auto. */
#ifndef TAS_FS_MODE
#define TAS_FS_MODE TAS5805M_FS_MODE_AUTO
#endif

#if TAS_FS_MODE == TAS5805M_FS_MODE_AUTO
#define TAS_SIG_CH_CTRL_INIT    0x00
#define TAS_CLOCK_DET_CTRL_INIT 0x00
#else
#define TAS_SIG_CH_CTRL_INIT    (TAS5805M_BCK_RATIO_32FS | TAS_FS_MODE)
#define TAS_CLOCK_DET_CTRL_INIT TAS5805M_DIS_DET_FS
#endif

#define STEP_DELAY_MS 0xFF // reg value meaning "wait `value` ms"

typedef struct {
  uint8_t reg;
  uint8_t value;
} tas5805m_step_t;

/* Adapted from sonocotta/esp32-tas5805m-dac "minimal" startup table
 * (exported from TI PurePath Console 3). The undocumented writes (0x46,
 * 0x7D, 0x7E, page 1 0x51) are factory values: keep them verbatim.
 * Follows datasheet 7.5.3.1: I2S clocks must already be running, HiZ
 * with DSP enabled, wait >= 5ms, configure, then Play. */
static const tas5805m_step_t init_sequence[] = {
  { TAS5805M_REG_PAGE,           0x00 },
  { TAS5805M_REG_BOOK,           0x00 },
  { TAS5805M_REG_DEVICE_CTRL_2,  TAS5805M_STATE_HIZ },
  { TAS5805M_REG_RESET_CTRL,     TAS5805M_RESET_ALL },
  { STEP_DELAY_MS,               5 },
  { TAS5805M_REG_DEVICE_CTRL_2,  TAS5805M_STATE_HIZ }, // reset set DIS_DSP again, clear it
  { STEP_DELAY_MS,               10 },
  { TAS5805M_REG_DEVICE_CTRL_2,  TAS5805M_STATE_DEEP_SLEEP },
  { 0x46,                        0x01 },
  { TAS5805M_REG_DEVICE_CTRL_2,  TAS5805M_STATE_HIZ },
  { TAS5805M_REG_ADR_PIN_CONFIG, TAS5805M_ADR_AS_FAULTZ },
  { TAS5805M_REG_ADR_PIN_CTRL,   TAS5805M_ADR_OE },
  { 0x7D,                        0x11 },
  { 0x7E,                        0xFF },
  { TAS5805M_REG_PAGE,           0x01 },
  { 0x51,                        0x05 },
  { TAS5805M_REG_PAGE,           0x00 },
  { TAS5805M_REG_BOOK,           0x00 },
  { TAS5805M_REG_DEVICE_CTRL_1,  TAS_DEVICE_CTRL_1_INIT },
  { TAS5805M_REG_SDOUT_SEL,      0x00 },
  { TAS5805M_REG_SAP_CTRL1,      TAS5805M_SAP_FMT_LJ | TAS5805M_SAP_WLEN_16 },
  { TAS5805M_REG_SAP_CTRL2,      0x00 }, // no data offset after the LRCLK edge
  { TAS5805M_REG_SIG_CH_CTRL,    TAS_SIG_CH_CTRL_INIT },
  { TAS5805M_REG_CLOCK_DET_CTRL, TAS_CLOCK_DET_CTRL_INIT },
  { TAS5805M_REG_DIG_VOL_CTRL,   TAS_VOLUME_INIT },
  { TAS5805M_REG_ANA_CTRL,       0x00 },
  { TAS5805M_REG_AGAIN,          TAS_AGAIN_INIT },
  { STEP_DELAY_MS,               5 },
  { TAS5805M_REG_DEVICE_CTRL_2,  TAS5805M_STATE_PLAY },
  { STEP_DELAY_MS,               10 },
  { TAS5805M_REG_FAULT_CLEAR,    TAS5805M_ANALOG_FAULT_CLEAR },
};

#define INIT_SEQUENCE_LEN (sizeof(init_sequence) / sizeof(init_sequence[0]))

static uint8_t tas_address = TAS5805M_ADDR_4K7;

void tas5805m_gpio_init(void) {
  TAS_PDN_DDR |= _BV(TAS_PDN_BIT);
  TAS_PDN_PORT &= (uint8_t)~_BV(TAS_PDN_BIT); // hold in shutdown

  // ADR is the address strap at PDN release, then FAULTZ (active low) after
  // init. Plain input, no MCU pull-up: the TXS0108E has its own, and an
  // extra one could change the strapped address.
  TAS_FAULT_DDR &= (uint8_t)~_BV(TAS_FAULT_BIT);
  TAS_FAULT_PORT &= (uint8_t)~_BV(TAS_FAULT_BIT);
}

void tas5805m_power_up(void) {
  TAS_PDN_PORT &= (uint8_t)~_BV(TAS_PDN_BIT);
  _delay_ms(20);
  TAS_PDN_PORT |= _BV(TAS_PDN_BIT);
  _delay_ms(10); // datasheet: >= 5ms before starting SCLK/LRCLK and I2C
}

static i2c_error_t tas_ping(uint8_t address) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(address);
  i2c_stop();
  return err;
}

// ADR has 15k on the PCB (0x2D) but 0x2C was seen on hardware: try both
i2c_error_t tas5805m_probe(void) {
  i2c_error_t err = tas_ping(TAS5805M_ADDR_4K7);
  if (err == I2C_ERROR_OK) {
    tas_address = TAS5805M_ADDR_4K7;
    return err;
  }
  err = tas_ping(TAS5805M_ADDR_15K);
  if (err == I2C_ERROR_OK) {
    tas_address = TAS5805M_ADDR_15K;
  }
  return err;
}

uint8_t tas5805m_address(void) {
  return tas_address;
}

i2c_error_t tas5805m_write_reg(uint8_t reg, uint8_t value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(tas_address);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_write_data(value);
  i2c_stop();
  return err;
}

i2c_error_t tas5805m_read_reg(uint8_t reg, uint8_t *value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(tas_address);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_start(); // repeated start
  if (err == I2C_ERROR_OK) err = i2c_read_address(tas_address);
  if (err == I2C_ERROR_OK) err = i2c_read_nack(value);
  i2c_stop();
  return err;
}

// I2S clocks must be running before this is called (datasheet 7.5.3.1)
i2c_error_t tas5805m_init(void) {
  for (uint8_t i = 0; i < INIT_SEQUENCE_LEN; i++) {
    const tas5805m_step_t *step = &init_sequence[i];

    if (step->reg == STEP_DELAY_MS) {
      for (uint8_t ms = 0; ms < step->value; ms++) {
        _delay_ms(1);
      }
      continue;
    }
    i2c_error_t err = tas5805m_write_reg(step->reg, step->value);
    if (err != I2C_ERROR_OK) {
      return err;
    }
  }
  return I2C_ERROR_OK;
}

// Clamped to TAS_VOLUME_LOUDEST to protect the speaker
i2c_error_t tas5805m_set_volume(uint8_t raw) {
  if (raw < TAS_VOLUME_LOUDEST) {
    raw = TAS_VOLUME_LOUDEST;
  }
  return tas5805m_write_reg(TAS5805M_REG_DIG_VOL_CTRL, raw);
}

// Soft mute: the chip ramps the volume, no pop
i2c_error_t tas5805m_set_mute(uint8_t mute) {
  uint8_t ctrl = TAS5805M_STATE_PLAY;
  if (mute) {
    ctrl |= TAS5805M_MUTE_BIT;
  }
  return tas5805m_write_reg(TAS5805M_REG_DEVICE_CTRL_2, ctrl);
}

i2c_error_t tas5805m_read_faults(tas5805m_faults_t *faults) {
  i2c_error_t err = tas5805m_read_reg(TAS5805M_REG_CHAN_FAULT, &faults->chan_fault);
  if (err == I2C_ERROR_OK) err = tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT1, &faults->global_fault1);
  if (err == I2C_ERROR_OK) err = tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT2, &faults->global_fault2);
  if (err == I2C_ERROR_OK) err = tas5805m_read_reg(TAS5805M_REG_OT_WARNING, &faults->ot_warning);
  return err;
}

i2c_error_t tas5805m_clear_faults(void) {
  return tas5805m_write_reg(TAS5805M_REG_FAULT_CLEAR, TAS5805M_ANALOG_FAULT_CLEAR);
}

uint8_t tas5805m_fault_present(const tas5805m_faults_t *faults) {
  return faults->chan_fault || faults->global_fault1 || faults->global_fault2 || faults->ot_warning;
}

uint8_t tas5805m_fault_pin_active(void) {
  return !(TAS_FAULT_PIN & _BV(TAS_FAULT_BIT));
}

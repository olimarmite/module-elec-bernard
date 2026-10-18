#ifndef TAS5805M_H
#define TAS5805M_H

#include <stdint.h>

#include "i2c.h"

typedef struct {
  uint8_t chan_fault;
  uint8_t global_fault1;
  uint8_t global_fault2;
  uint8_t ot_warning;
} tas5805m_faults_t;

void tas5805m_gpio_init(void);
void tas5805m_power_up(void);
i2c_error_t tas5805m_probe(void);
uint8_t tas5805m_address(void);

i2c_error_t tas5805m_write_reg(uint8_t reg, uint8_t value);
i2c_error_t tas5805m_read_reg(uint8_t reg, uint8_t *value);

i2c_error_t tas5805m_init(void);
i2c_error_t tas5805m_set_volume(uint8_t raw, void (*idle)(void));
void tas5805m_keep_volume(uint8_t raw); // amp off: applied by the next tas5805m_init()
uint8_t tas5805m_volume(void);
int8_t tas5805m_loudness_x2(void);
i2c_error_t tas5805m_verify_biquad(uint8_t index, uint8_t *diff, void (*idle)(void));
i2c_error_t tas5805m_set_mute(uint8_t mute);
i2c_error_t tas5805m_read_faults(tas5805m_faults_t *faults);
i2c_error_t tas5805m_clear_faults(void);
uint8_t tas5805m_fault_present(const tas5805m_faults_t *faults);
uint8_t tas5805m_fault_pin_active(void);
uint16_t tas5805m_highpass_hz(void);
uint8_t tas5805m_highpass_order(void);
uint16_t tas5805m_lowpass_hz(void);
uint16_t tas5805m_linkwitz_hz(void);
uint16_t tas5805m_box_ml(void);

#endif

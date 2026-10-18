#ifndef TAS5805M_H
#define TAS5805M_H

#include <stdint.h>
#include "i2c.h"

/* TI TAS5805M class D amp (PBTL, mono) through the TXS0108E level shifter.
 * PDN on PC2 (active low). Answers on I2C only with PVDD on (even with
 * DVDD present). Address 0x2C on the board although the datasheet gives
 * 0x2D for R6 = 15k: both are tried. */

#define TAS5805M_ADDR_4K7 0x2C // seen on the board
#define TAS5805M_ADDR_15K 0x2D // datasheet, ADR 15k to DVDD

// Book 0 / page 0 registers (datasheet SLASEH5D)
#define TAS5805M_REG_DEVICE_CTRL_2 0x03 // reset 0x10
#define TAS5805M_REG_DIG_VOL 0x4C       // reset 0x30
#define TAS5805M_REG_DIE_ID 0x67        // reset 0x00
#define TAS5805M_REG_POWER_STATE 0x68   // 0 deep sleep, 1 sleep, 2 HiZ, 3 play

void tas5805m_power_up(void);  // PDN low 20 ms then high + 10 ms (blocking, boot only)
uint8_t tas5805m_probe(void);  // 1 if the amp answers (its address is kept)
uint8_t tas5805m_address(void); // 0 until found

i2c_error_t tas5805m_read_reg(uint8_t reg, uint8_t *value);
i2c_error_t tas5805m_write_reg(uint8_t reg, uint8_t value);

#endif

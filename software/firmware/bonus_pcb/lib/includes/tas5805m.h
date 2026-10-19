#ifndef TAS5805M_H
#define TAS5805M_H

#include <stdint.h>
#include "i2c.h"
#include "tas5805m_regs.h"

/* TI TAS5805M class D amp (PBTL, mono) through the TXS0108E level shifter.
 * PDN on PC2 (active low), ADR/FAULTZ on PC3. Answers on I2C only with
 * PVDD on (even with DVDD present). Address 0x2C on the board although the
 * datasheet gives 0x2D for R6 = 15k: both are tried. */

#define TAS5805M_ADDR_4K7 0x2C // seen on the board
#define TAS5805M_ADDR_15K 0x2D // datasheet, ADR 15k to DVDD

typedef struct
{
    uint8_t chanFault;
    uint8_t globalFault1;
    uint8_t globalFault2;
    uint8_t otWarning;
} tas5805m_faults_t;

void tas5805m_shutdown(void);  // PDN held low: amp off (first thing at boot)
void tas5805m_power_up(void);  // PDN low 20 ms then high + 10 ms (blocking, boot only)
uint8_t tas5805m_probe(void);  // 1 if the amp answers (its address is kept)
uint8_t tas5805m_address(void); // 0 until found

i2c_error_t tas5805m_read_reg(uint8_t reg, uint8_t *value);
i2c_error_t tas5805m_write_reg(uint8_t reg, uint8_t value);

// Start-up sequence up to HiZ: LJ 16 bits, PBTL, FAULTZ on ADR, minimum
// analog gain, volume muted (blocking ~15 ms, boot only)
i2c_error_t tas5805m_init(void);
// EQ biquad `index` (0 = BQ1) from 20 bytes (b0 b1 b2 -a1 -a2, Q5.27 MSB first),
// back to book 0 / page 0 after
i2c_error_t tas5805m_write_biquad(uint8_t index, const uint8_t *bytes);
i2c_error_t tas5805m_read_biquad(uint8_t index, uint8_t *bytes); // same layout, back to book 0 / page 0
i2c_error_t tas5805m_set_state(uint8_t state); // TAS5805M_STATE_*, keeps the DSP on
i2c_error_t tas5805m_read_faults(tas5805m_faults_t *faults);
i2c_error_t tas5805m_clear_faults(void); // the latched ones (clock fault seen before the I2S...)
uint8_t tas5805m_fault_pin_active(void); // FAULTZ low

#endif

/*
 * tas5805m.h - minimal bare-metal control driver for the TI TAS5805M
 * Class-D amplifier, targeting ATmega1284P + the I2C (twi.c) and
 * I2S-over-USART0 (i2s_usart.c) drivers in this project.
 *
 * Scope (deliberately small, matching the "prove the wiring, mono
 * audio" milestone): power-up sequencing via the PDN pin, the known-
 * good register init sequence (adapted from the TI PurePath export
 * used by github.com/sonocotta/esp32-tas5805m-dac, cross-checked
 * against the TAS5805M datasheet), volume, mute, and fault reporting.
 * DSP/EQ/biquad configuration, PBTL mode and multi-channel mixing are
 * intentionally left out for now - see README.md for how to extend.
 */
#ifndef TAS5805M_H
#define TAS5805M_H

#include <stdint.h>
#include <stdbool.h>

typedef struct {
    uint8_t chan_fault;    /* TAS5805M_REG_CHAN_FAULT   (0x70) */
    uint8_t global_fault1; /* TAS5805M_REG_GLOBAL_FAULT1 (0x71) */
    uint8_t global_fault2; /* TAS5805M_REG_GLOBAL_FAULT2 (0x72) */
    uint8_t ot_warning;    /* TAS5805M_REG_OT_WARNING   (0x73) */
} tas5805m_fault_t;

/* Sets up the PDN pin and (optionally) the FAULT pin as configured in
 * config.h. Call this once, before twi_init()/i2s_init() if you like
 * -- order relative to those doesn't matter, but tas5805m_init()
 * below needs both I2C and I2S already running. */
void tas5805m_gpio_init(void);

/* Runs the PDN power-up pulse (see datasheet: PDN low >= a few ms,
 * then high, then wait for the chip to be I2C-ready) followed by the
 * register init sequence over I2C at address `i2c_addr`, and finally
 * puts the chip into PLAY state.
 *
 * IMPORTANT: the I2S clock (i2s_init()+i2s_start()) must already be
 * running with a stable BCLK *before* you call this, because the
 * TAS5805M's internal PLL locks to BCLK and several of the register
 * writes below depend on/verify clock presence.
 *
 * Returns true if every I2C transaction in the sequence was ACKed.
 * This is NOT a guarantee audio is flowing (that needs the I2S clock
 * to be correctly framed too) - it only confirms the control port
 * wiring/address is right.
 */
bool tas5805m_init(uint8_t i2c_addr);

/* Digital volume, raw register value: 0x00 = +24 dB (loudest),
 * 0x30 = 0 dB (default), 0xFF = mute. See TAS5805M_VOLUME_* in
 * tas5805m_regs.h. */
bool tas5805m_set_volume(uint8_t i2c_addr, uint8_t raw_volume);

/* Software mute via DEVICE_CTRL_2 bit 3 (keeps PLAY state, ramps
 * output to silence) rather than the digital volume register. */
bool tas5805m_set_mute(uint8_t i2c_addr, bool mute);

/* Reads the four fault/status registers. Returns true if the I2C
 * reads succeeded (regardless of whether any fault bit is set). */
bool tas5805m_read_faults(uint8_t i2c_addr, tas5805m_fault_t *out);

/* True if `f` has any fault or over-temp-warning bit set. */
bool tas5805m_fault_present(const tas5805m_fault_t *f);

/* Clears latched analog fault bits (write-1-to-clear pulse on
 * FAULT_CLEAR). Does not fix the underlying condition, if any. */
bool tas5805m_clear_faults(uint8_t i2c_addr);

#if defined(TAS_HAVE_FAULT_PIN)
/* Reads the hardware FAULT pin (active LOW, open-drain with
 * pull-up). Only meaningful if your wiring didn't repurpose that pin
 * (the init sequence's ADR_PIN_CONFIG write reassigns the shared
 * ADR/FAULT pin to FAULT-output mode, matching config.h's default). */
bool tas5805m_fault_pin_active(void);
#endif

#endif /* TAS5805M_H */

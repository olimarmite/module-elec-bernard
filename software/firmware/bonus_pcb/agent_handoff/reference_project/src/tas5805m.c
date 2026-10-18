#include "tas5805m.h"
#include "tas5805m_regs.h"
#include "twi.h"
#include "config.h"

#include <avr/io.h>
#include <util/delay.h>
#include <stddef.h>

/* --------------------------------------------------------------- */
/* Register init sequence.                                          */
/*                                                                   */
/* Adapted from the "minimal" known-good startup table in           */
/* github.com/sonocotta/esp32-tas5805m-dac                          */
/* (startup/tas5805m_2.0+minimal.h), which is itself exported from   */
/* TI's PurePath Console tool. That project runs this exact sequence */
/* on real hardware in BTL stereo mode with no DSP/EQ coefficients   */
/* loaded, which is exactly the "get sound out, don't worry about    */
/* DSP yet" starting point we want here.                             */
/*                                                                   */
/* Two differences from that reference:                              */
/*   - the address/book/page bookkeeping is the same, but expressed  */
/*     as explicit reg/value pairs instead of relying on the ESP-IDF */
/*     burst-write helper.                                           */
/*   - we explicitly write SAP_CTRL1 (0x33) to select 16-bit         */
/*     left-justified format, matching what i2s_usart.c actually     */
/*     generates (see the confidence note on that register in        */
/*     tas5805m_regs.h). The reference project leaves this register  */
/*     at its power-on default because ESP-IDF's I2S peripheral is   */
/*     configured to produce whatever that default expects.          */
/* --------------------------------------------------------------- */
#define STEP_DELAY_MS 0xFFu /* sentinel reg value meaning "delay `val` ms" */

/* DEVICE_CTRL_1 value for the output-stage mode selected in config.h
 * (TAS_OUTPUT_PBTL). This has to match the physical OUT_A/OUT_B wiring
 * - see the comment on TAS_OUTPUT_PBTL in config.h. */
#if TAS_OUTPUT_PBTL
#define TAS_DEVICE_CTRL_1_INIT TAS5805M_DEVICE_CTRL_1_PBTL
#else
#define TAS_DEVICE_CTRL_1_INIT 0x00
#endif

typedef struct {
    uint8_t reg;
    uint8_t val;
} tas5805m_step_t;

static const tas5805m_step_t INIT_SEQUENCE[] = {
    { TAS5805M_REG_PAGE,          0x00 },
    { TAS5805M_REG_BOOK,          0x00 },
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { TAS5805M_REG_RESET_CTRL,    0x11 }, /* reset registers + DSP core */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { STEP_DELAY_MS,              10 },
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_DEEP_SLEEP },
    { 0x46,                       0x01 }, /* factory-recommended, undocumented in public map */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ },
    { TAS5805M_REG_ADR_PIN_CONFIG,0x0B },
    { TAS5805M_REG_ADR_PIN_CTRL,  0x01 },
    { 0x7D,                       0x11 }, /* factory-recommended, undocumented in public map */
    { 0x7E,                       0xFF }, /* factory-recommended, undocumented in public map */
    { TAS5805M_REG_PAGE,          0x01 },
    { 0x51,                       0x05 }, /* page-1 clock trim, factory-recommended */
    { TAS5805M_REG_PAGE,          0x00 },
    { TAS5805M_REG_BOOK,          0x00 },
    { TAS5805M_REG_DEVICE_CTRL_1, TAS_DEVICE_CTRL_1_INIT }, /* BTL or PBTL per config.h, default PWM modulation/rate */
    { TAS5805M_REG_SDOUT_SEL,     0x00 },
    { TAS5805M_REG_SAP_CTRL1,     TAS5805M_SAP_FMT_LJ | TAS5805M_SAP_WLEN_16 },
    { TAS5805M_REG_DIG_VOL_CTRL,  TAS5805M_VOLUME_0DB },
    { TAS5805M_REG_ANA_CTRL,      0x00 },
    { TAS5805M_REG_AGAIN,         0x00 }, /* 0 dB analog gain */
    { TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_PLAY },
    { TAS5805M_REG_FAULT_CLEAR,   TAS5805M_ANALOG_FAULT_CLEAR },
};
#define INIT_SEQUENCE_LEN (sizeof(INIT_SEQUENCE) / sizeof(INIT_SEQUENCE[0]))

void tas5805m_gpio_init(void)
{
    TAS_PDN_DDR |= (1 << TAS_PDN_BIT);
    TAS_PDN_PORT &= (uint8_t)~(1 << TAS_PDN_BIT); /* hold in shutdown */

#if defined(TAS_HAVE_FAULT_PIN)
    TAS_FAULT_DDR &= (uint8_t)~(1 << TAS_FAULT_BIT);  /* input */
    TAS_FAULT_PORT |= (1 << TAS_FAULT_BIT);           /* enable pull-up */
#endif
}

static void tas5805m_power_up_pulse(void)
{
    TAS_PDN_PORT &= (uint8_t)~(1 << TAS_PDN_BIT);
    _delay_ms(20);
    TAS_PDN_PORT |= (1 << TAS_PDN_BIT);
    _delay_ms(100); /* let internal regulators/clocks settle before I2C */
}

bool tas5805m_init(uint8_t i2c_addr)
{
    tas5805m_power_up_pulse();

    bool ok = true;
    for (uint8_t i = 0; i < INIT_SEQUENCE_LEN; i++) {
        const tas5805m_step_t *s = &INIT_SEQUENCE[i];
        if (s->reg == STEP_DELAY_MS) {
            for (uint8_t d = 0; d < s->val; d++) {
                _delay_ms(1);
            }
            continue;
        }
        if (!twi_write_reg(i2c_addr, s->reg, s->val)) {
            ok = false;
            /* keep going - useful for debugging which step NAKed via
             * the fault/status registers, and harmless to attempt the
             * rest of the sequence. */
        }
    }
    return ok;
}

bool tas5805m_set_volume(uint8_t i2c_addr, uint8_t raw_volume)
{
    return twi_write_reg(i2c_addr, TAS5805M_REG_DIG_VOL_CTRL, raw_volume);
}

bool tas5805m_set_mute(uint8_t i2c_addr, bool mute)
{
    uint8_t state = TAS5805M_STATE_PLAY | (mute ? TAS5805M_STATE_MUTE_BIT : 0);
    return twi_write_reg(i2c_addr, TAS5805M_REG_DEVICE_CTRL_2, state);
}

bool tas5805m_read_faults(uint8_t i2c_addr, tas5805m_fault_t *out)
{
    bool ok = true;
    ok = ok && twi_read_reg(i2c_addr, TAS5805M_REG_CHAN_FAULT, &out->chan_fault);
    ok = ok && twi_read_reg(i2c_addr, TAS5805M_REG_GLOBAL_FAULT1, &out->global_fault1);
    ok = ok && twi_read_reg(i2c_addr, TAS5805M_REG_GLOBAL_FAULT2, &out->global_fault2);
    ok = ok && twi_read_reg(i2c_addr, TAS5805M_REG_OT_WARNING, &out->ot_warning);
    return ok;
}

bool tas5805m_fault_present(const tas5805m_fault_t *f)
{
    return (f->chan_fault != 0) || (f->global_fault1 != 0) ||
           (f->global_fault2 != 0) || (f->ot_warning != 0);
}

bool tas5805m_clear_faults(uint8_t i2c_addr)
{
    return twi_write_reg(i2c_addr, TAS5805M_REG_FAULT_CLEAR, TAS5805M_ANALOG_FAULT_CLEAR);
}

#if defined(TAS_HAVE_FAULT_PIN)
bool tas5805m_fault_pin_active(void)
{
    return (TAS_FAULT_PIN & (1 << TAS_FAULT_BIT)) == 0; /* active low */
}
#endif

#include "tas5805m.h"
#include "time.h"

#include <avr/io.h>

#define TAS_PDN_PIN PC2
#define TAS_FAULT_PIN PC3 // ADR at PDN release, then FAULTZ (active low)

#define STEP_WAIT_MS 0xFF // reg value meaning "wait `value` ms"

typedef struct
{
    uint8_t reg;
    uint8_t value;
} tas_step_t;

/* From the previous firmware (proven on the board), itself from the TI
 * PurePath Console 3 "minimal" startup table of sonocotta/esp32-tas5805m-dac.
 * The undocumented writes (0x46, 0x7D, 0x7E, page 1 0x51) are factory
 * values: keep them as is. Datasheet 7.5.3.1: HiZ with the DSP on, wait
 * >= 5 ms, configure. DSP coefficients and Play come later. */
static const tas_step_t initSequence[] = {
    {TAS5805M_REG_PAGE, 0x00},
    {TAS5805M_REG_BOOK, 0x00},
    {TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ},
    {TAS5805M_REG_RESET_CTRL, TAS5805M_RESET_ALL},
    {STEP_WAIT_MS, 5},
    {TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ}, // the reset set DIS_DSP again
    {STEP_WAIT_MS, 10},
    {TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_DEEP_SLEEP},
    {0x46, 0x01},
    {TAS5805M_REG_DEVICE_CTRL_2, TAS5805M_STATE_HIZ},
    {TAS5805M_REG_ADR_PIN_CONFIG, TAS5805M_ADR_AS_FAULTZ},
    {TAS5805M_REG_ADR_PIN_CTRL, TAS5805M_ADR_OE},
    {0x7D, 0x11},
    {0x7E, 0xFF},
    {TAS5805M_REG_PAGE, 0x01},
    {0x51, 0x05},
    {TAS5805M_REG_PAGE, 0x00},
    {TAS5805M_REG_BOOK, 0x00},
    {TAS5805M_REG_DEVICE_CTRL_1, TAS5805M_PBTL},
    {TAS5805M_REG_SDOUT_SEL, 0x00},
    {TAS5805M_REG_SAP_CTRL1, TAS5805M_SAP_LJ_16},
    {TAS5805M_REG_SAP_CTRL2, 0x00},     // no data offset after the LRCLK edge
    {TAS5805M_REG_SIG_CH_CTRL, 0x00},   // sample rate auto detected
    {TAS5805M_REG_CLOCK_DET_CTRL, 0x00},
    {TAS5805M_REG_DIG_VOL, TAS5805M_VOLUME_MUTE},
    {TAS5805M_REG_ANA_CTRL, 0x00},
    {TAS5805M_REG_AGAIN, TAS5805M_AGAIN_MIN}, // no speaker protection yet: quietest
};

static uint8_t tasAddress;

static void wait_ms(uint16_t ms)
{
    uint16_t start = millis();

    while (millis_since(start) < ms)
    {
    }
}

void tas5805m_shutdown(void)
{
    // PDN (PC2) and FAULTZ (PC3) are also JTAG pins (TCK, TMS): JTAG off, or
    // PC2 cannot drive PDN. JTD must be written twice within 4 cycles
    uint8_t mcucr = MCUCR | (1 << JTD);
    MCUCR = mcucr;
    MCUCR = mcucr;

    // ADR / FAULTZ: plain input, no pull-up (the TXS0108E has its own, one
    // more could change the strapped address)
    DDRC &= ~(1 << TAS_FAULT_PIN);
    PORTC &= ~(1 << TAS_FAULT_PIN);

    PORTC &= ~(1 << TAS_PDN_PIN);
    DDRC |= (1 << TAS_PDN_PIN);
}

void tas5805m_power_up(void)
{
    tas5805m_shutdown();
    wait_ms(20);
    PORTC |= (1 << TAS_PDN_PIN);
    wait_ms(10); // datasheet: >= 5 ms before I2C and the I2S clocks
}

uint8_t tas5805m_probe(void)
{
    if (i2c_ping(TAS5805M_ADDR_4K7))
    {
        tasAddress = TAS5805M_ADDR_4K7;
    }
    else if (i2c_ping(TAS5805M_ADDR_15K))
    {
        tasAddress = TAS5805M_ADDR_15K;
    }
    else
    {
        tasAddress = 0;
    }
    return tasAddress != 0;
}

uint8_t tas5805m_address(void)
{
    return tasAddress;
}

i2c_error_t tas5805m_read_reg(uint8_t reg, uint8_t *value)
{
    i2c_error_t error = i2c_start();

    if (error == I2C_ERROR_OK)
        error = i2c_write_address(tasAddress);
    if (error == I2C_ERROR_OK)
        error = i2c_write_data(reg);
    if (error == I2C_ERROR_OK)
        error = i2c_start(); // repeated start
    if (error == I2C_ERROR_OK)
        error = i2c_read_address(tasAddress);
    if (error == I2C_ERROR_OK)
        error = i2c_read_nack(value);
    i2c_stop();
    return error;
}

i2c_error_t tas5805m_write_reg(uint8_t reg, uint8_t value)
{
    i2c_error_t error = i2c_start();

    if (error == I2C_ERROR_OK)
        error = i2c_write_address(tasAddress);
    if (error == I2C_ERROR_OK)
        error = i2c_write_data(reg);
    if (error == I2C_ERROR_OK)
        error = i2c_write_data(value);
    i2c_stop();
    return error;
}

i2c_error_t tas5805m_init(void)
{
    for (uint8_t i = 0; i < sizeof(initSequence) / sizeof(initSequence[0]); i++)
    {
        if (initSequence[i].reg == STEP_WAIT_MS)
        {
            wait_ms(initSequence[i].value);
            continue;
        }
        i2c_error_t error = tas5805m_write_reg(initSequence[i].reg, initSequence[i].value);
        if (error != I2C_ERROR_OK)
        {
            return error;
        }
    }
    return I2C_ERROR_OK;
}

static i2c_error_t select_book_page(uint8_t book, uint8_t page)
{
    i2c_error_t error = tas5805m_write_reg(TAS5805M_REG_PAGE, 0x00);

    if (error == I2C_ERROR_OK)
        error = tas5805m_write_reg(TAS5805M_REG_BOOK, book);
    if (error == I2C_ERROR_OK)
        error = tas5805m_write_reg(TAS5805M_REG_PAGE, page);
    return error;
}

// Several bytes in one transaction: the chip increments the address
static i2c_error_t write_block(uint8_t reg, const uint8_t *bytes, uint8_t len)
{
    i2c_error_t error = i2c_start();

    if (error == I2C_ERROR_OK)
        error = i2c_write_address(tasAddress);
    if (error == I2C_ERROR_OK)
        error = i2c_write_data(reg);
    for (uint8_t i = 0; i < len && error == I2C_ERROR_OK; i++)
    {
        error = i2c_write_data(bytes[i]);
    }
    i2c_stop();
    return error;
}

i2c_error_t tas5805m_write_biquad(uint8_t index, const uint8_t *bytes)
{
    i2c_error_t error = select_book_page(TAS5805M_BOOK_EQ, TAS5805M_PAGE_EQ);

    if (error == I2C_ERROR_OK)
    {
        error = write_block(TAS5805M_EQ_BQ1_ADDR + index * TAS5805M_BQ_BYTES, bytes, TAS5805M_BQ_BYTES);
    }
    i2c_error_t back = select_book_page(0x00, 0x00);
    return error != I2C_ERROR_OK ? error : back;
}

i2c_error_t tas5805m_read_biquad(uint8_t index, uint8_t *bytes)
{
    i2c_error_t error = select_book_page(TAS5805M_BOOK_EQ, TAS5805M_PAGE_EQ);
    uint8_t reg = TAS5805M_EQ_BQ1_ADDR + index * TAS5805M_BQ_BYTES;

    for (uint8_t i = 0; i < TAS5805M_BQ_BYTES && error == I2C_ERROR_OK; i++)
    {
        error = tas5805m_read_reg(reg + i, &bytes[i]);
    }
    i2c_error_t back = select_book_page(0x00, 0x00);
    return error != I2C_ERROR_OK ? error : back;
}

i2c_error_t tas5805m_set_state(uint8_t state)
{
    return tas5805m_write_reg(TAS5805M_REG_DEVICE_CTRL_2, state);
}

i2c_error_t tas5805m_clear_faults(void)
{
    return tas5805m_write_reg(TAS5805M_REG_FAULT_CLEAR, TAS5805M_ANALOG_FAULT_CLEAR);
}

i2c_error_t tas5805m_read_faults(tas5805m_faults_t *faults)
{
    i2c_error_t error = tas5805m_read_reg(TAS5805M_REG_CHAN_FAULT, &faults->chanFault);

    if (error == I2C_ERROR_OK)
        error = tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT1, &faults->globalFault1);
    if (error == I2C_ERROR_OK)
        error = tas5805m_read_reg(TAS5805M_REG_GLOBAL_FAULT2, &faults->globalFault2);
    if (error == I2C_ERROR_OK)
        error = tas5805m_read_reg(TAS5805M_REG_OT_WARNING, &faults->otWarning);
    return error;
}

uint8_t tas5805m_fault_pin_active(void)
{
    return (PINC & (1 << TAS_FAULT_PIN)) == 0;
}

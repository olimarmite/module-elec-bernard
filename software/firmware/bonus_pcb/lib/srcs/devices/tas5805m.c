#include "tas5805m.h"
#include "time.h"

#include <avr/io.h>

#define TAS_PDN_PIN PC2

static uint8_t tasAddress;

static void wait_ms(uint16_t ms)
{
    uint16_t start = millis();

    while (millis_since(start) < ms)
    {
    }
}

void tas5805m_power_up(void)
{
    DDRC |= (1 << TAS_PDN_PIN);
    PORTC &= ~(1 << TAS_PDN_PIN);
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

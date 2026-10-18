#include "i2c.h"

#include <avr/io.h>
#include <util/twi.h>

// Wait loop is ~10 cycles/iteration (0.625 us @ 16 MHz). One byte takes ~90 us
// at 100 kHz (~23 us at 400 kHz), so 4000 iterations (~2.5 ms) only trips on a dead bus
#define I2C_TIMEOUT 4000

void i2c_init(uint8_t bdiv)
{
    TWSR = 0; // prescaler 1
    TWBR = bdiv;
}

i2c_error_t i2c_wait(void)
{
    uint16_t timeout = I2C_TIMEOUT;

    while (!(TWCR & (1 << TWINT)) && timeout > 0)
    {
        timeout--;
    }
    if (!(TWCR & (1 << TWINT))) // the flag, not the counter: it may have been set on the last turn
    {
        TWCR = 0;
        return I2C_ERROR_TIMEOUT;
    }
    return I2C_ERROR_OK;
}

uint8_t i2c_status(void)
{
    return TWSR & 0xF8; // without the prescaler bits
}

i2c_error_t i2c_start(void)
{
    TWCR = (1 << TWINT)  // cleared to start the next action
         | (1 << TWEN)   // TWI on
         | (1 << TWSTA); // start condition

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    uint8_t status = i2c_status();
    if (status != TW_START && status != TW_REP_START)
    {
        return I2C_ERROR_START_FAILED;
    }
    return I2C_ERROR_OK;
}

i2c_error_t i2c_stop(void)
{
    uint16_t timeout = I2C_TIMEOUT;

    TWCR = (1 << TWINT) | (1 << TWEN) | (1 << TWSTO); // stop condition
    while ((TWCR & (1 << TWSTO)) && timeout > 0)
    {
        timeout--;
    }
    if (TWCR & (1 << TWSTO))
    {
        TWCR = 0;
        return I2C_ERROR_TIMEOUT;
    }
    return I2C_ERROR_OK;
}

i2c_error_t i2c_write_address(uint8_t address)
{
    TWDR = (uint8_t)((address << 1) | TW_WRITE);
    TWCR = (1 << TWINT) | (1 << TWEN);

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    if (i2c_status() != TW_MT_SLA_ACK)
    {
        return I2C_ERROR_WRITE_ADDRESS_FAILED;
    }
    return I2C_ERROR_OK;
}

i2c_error_t i2c_write_data(uint8_t data)
{
    TWDR = data;
    TWCR = (1 << TWINT) | (1 << TWEN);

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    if (i2c_status() != TW_MT_DATA_ACK)
    {
        return I2C_ERROR_WRITE_DATA_FAILED;
    }
    return I2C_ERROR_OK;
}

i2c_error_t i2c_read_address(uint8_t address)
{
    TWDR = (uint8_t)((address << 1) | TW_READ);
    TWCR = (1 << TWINT) | (1 << TWEN);

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    if (i2c_status() != TW_MR_SLA_ACK)
    {
        return I2C_ERROR_READ_ADDRESS_FAILED;
    }
    return I2C_ERROR_OK;
}

i2c_error_t i2c_read_ack(uint8_t *data)
{
    TWCR = (1 << TWINT) | (1 << TWEN) | (1 << TWEA); // TWEA: ACK, more bytes wanted

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    *data = TWDR;
    return I2C_ERROR_OK;
}

i2c_error_t i2c_read_nack(uint8_t *data)
{
    TWCR = (1 << TWINT) | (1 << TWEN); // NACK: last byte

    if (i2c_wait() == I2C_ERROR_TIMEOUT)
    {
        return I2C_ERROR_TIMEOUT;
    }
    *data = TWDR;
    return I2C_ERROR_OK;
}

uint8_t i2c_ping(uint8_t address)
{
    i2c_error_t error = i2c_start();

    if (error == I2C_ERROR_OK)
    {
        error = i2c_write_address(address);
    }
    i2c_stop();
    return error == I2C_ERROR_OK;
}

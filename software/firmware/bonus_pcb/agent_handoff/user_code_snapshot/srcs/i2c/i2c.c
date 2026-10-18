#include "i2c.h"

#include <avr/io.h>
#include <avr/sfr_defs.h>
#include <util/twi.h>

#define I2C_TIMEOUT 100

void i2c_init(uint8_t bdiv) {
  TWSR = 0;
  TWBR = bdiv;
}

i2c_error_t i2c_wait(void) {
  uint8_t timeout = I2C_TIMEOUT;
  while (!(TWCR & _BV(TWINT)) && timeout > 0) {
    timeout--;
  }
  if (timeout == 0) {
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

uint8_t i2c_status(void) {
  return TWSR & 0xF8;
}

i2c_error_t i2c_start(void) {
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWSTA);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  uint8_t status = i2c_status();
  if (status != TW_START && status != TW_REP_START) {
    return I2C_ERROR_START_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_stop(void) {
  uint8_t timeout = I2C_TIMEOUT;
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWSTO);
  while (TWCR & _BV(TWSTO) && timeout > 0) {
    timeout--;
  }
  if (timeout == 0) {
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_address(uint8_t address) {
  TWDR = (uint8_t)((address << 1) | TW_WRITE);
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MT_SLA_ACK) {
    return I2C_ERROR_WRITE_ADDRESS_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_data(uint8_t data) {
  TWDR = data;
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MT_DATA_ACK) {
    return I2C_ERROR_WRITE_DATA_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_adress(uint8_t address) {
  TWDR = (uint8_t)((address << 1) | TW_READ);
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  if (i2c_status() != TW_MR_SLA_ACK) {
    return I2C_ERROR_READ_ADDRESS_FAILED;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_nack(uint8_t *data) {
  TWCR = _BV(TWINT) | _BV(TWEN);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  *data = TWDR;
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_ack(uint8_t *data) {
  TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWEA);
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  *data = TWDR;
  return I2C_ERROR_OK;
}

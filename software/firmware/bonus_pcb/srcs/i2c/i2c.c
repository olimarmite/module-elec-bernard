#include <avr/io.h>
#include <avr/sfr_defs.h>
#include <stdint.h>
#include <util/twi.h>

#include "i2c.h"

// Wait loop is ~10 cycles/iteration (0.625us @ 16MHz). One byte takes ~90us
// at 100kHz (~23us at 400kHz), so 4000 iterations (~2.5ms) only trips on a dead bus.
#define I2C_TIMEOUT 4000





// MASTER :
void i2c_init(uint8_t bdiv) {
  TWSR = 0; // Sets prescaler to 0
  // TWSR = _BV(TWPS0);
  TWBR = bdiv; // Sets TWBR val
}

i2c_error_t i2c_wait(void) {
  uint16_t timeout = I2C_TIMEOUT;
  while (!(TWCR & _BV(TWINT)) && timeout > 0)
  {
    timeout--;
  }
  if (!(TWCR & _BV(TWINT))) { // Check the flag, not the counter (it may have been set on the last turn)
    TWCR = 0;
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

uint8_t i2c_status(void) {
  return TWSR & 0xF8; // Mask the prescaler bits 
}

i2c_error_t i2c_start(void) {
  TWCR                // TWI Control Register
      = _BV(TWINT)    // Need to be cleared to pass at the next action
        | _BV(TWEN)   // Activates the TWI interface
        | _BV(TWSTA); // Send message as master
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
  uint16_t timeout = I2C_TIMEOUT;
  TWCR = _BV(TWINT)    // Need to be cleared to pass at the next action
         | _BV(TWEN)   // Activates the TWI interface
         | _BV(TWSTO); // Stop condition (End the transmission)
  while (TWCR & _BV(TWSTO) && timeout > 0) {
    timeout--;
  }
  if (TWCR & _BV(TWSTO)) {
    TWCR = 0;
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_address(uint8_t address) {

  TWDR = (uint8_t)((address << 1) | TW_WRITE); // Load the address into the data register
  TWCR = _BV(TWINT)   // Need to be cleared to pass at the next action
         | _BV(TWEN); // Activates the TWI interface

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
  TWCR = _BV(TWINT)   // Need to be cleared to pass at the next action
         | _BV(TWEN); // Activates the TWI interface
  
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }

  if (i2c_status() != TW_MT_DATA_ACK) {
    return I2C_ERROR_WRITE_DATA_FAILED;
  }

  return I2C_ERROR_OK;
}


i2c_error_t i2c_read_address(uint8_t address) {
  TWDR = (uint8_t)((address << 1) | TW_READ); // Load the address into the data register
  TWCR = _BV(TWINT)   // Need to be cleared to pass at the next action
         | _BV(TWEN); // Activates the TWI interface

  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }

  if (i2c_status() != TW_MR_SLA_ACK) {
    return I2C_ERROR_READ_ADDRESS_FAILED;
  }

  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_nack(uint8_t *data) { // Read a byte and send NACK (Stop receiving data)

  TWCR = _BV(TWINT)   // Need to be cleared to pass at the next action
         | _BV(TWEN); // Activates the TWI interface

  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }
  *data = TWDR;
  return I2C_ERROR_OK;
}

i2c_error_t i2c_read_ack(uint8_t *data) { // Read a byte and send ACK (Gime me more data please)
  TWCR =  _BV(TWINT) | _BV(TWEN) | _BV(TWEA); // TWEA = Acknowledge
  if (i2c_wait() == I2C_ERROR_TIMEOUT) {
    return I2C_ERROR_TIMEOUT;
  }

  *data = TWDR;
  return I2C_ERROR_OK;
}




// Example of usage (not built, define I2C_EXAMPLE to compile it) :

#ifdef I2C_EXAMPLE
void i2c_example(void);
void i2c_example(void) {
  i2c_init(0x20); // Initialize I2C with a bit rate divider of 0x20

  if (i2c_start() != I2C_ERROR_OK) {
    // Handle start error
    return;
  }

  if (i2c_write_address(0x50) != I2C_ERROR_OK) {
    // Handle address write error
    i2c_stop();
    return;
  }

  if (i2c_write_data(0xA5) != I2C_ERROR_OK) {
    // Handle data write error
    i2c_stop();
    return;
  }

  if (i2c_start() != I2C_ERROR_OK) {
    // Handle repeated start error
    i2c_stop();
    return;
  }

  if (i2c_read_address(0x50) != I2C_ERROR_OK) {
    // Handle address read error
    i2c_stop();
    return;
  }
  
  uint8_t data;

  if (i2c_read_ack(&data) != I2C_ERROR_OK) {
    // Handle data read error
    i2c_stop();
    return;
  }

  if (i2c_read_nack(&data) != I2C_ERROR_OK) {
    // Handle data read error
    i2c_stop();
    return;
  }

  i2c_stop(); // Stop the I2C communication
}
#endif

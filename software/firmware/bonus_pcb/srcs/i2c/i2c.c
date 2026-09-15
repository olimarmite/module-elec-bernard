// #include "i2c.h"

#include <avr/io.h>
#include <avr/sfr_defs.h>
#include <stdint.h>
#include <util/twi.h>

#include "i2c.h"

#define I2C_TIMEOUT 255 // uint8_t Timeout counter to avoid infinite loop





// MASTER :
void i2c_init(uint8_t bdiv) {
  TWSR = 0; // Sets prescaler to 0
  // TWSR = _BV(TWPS0);
  TWBR = bdiv; // Sets TWBR val
}

i2c_error_t i2c_wait(void) {
  uint8_t timeout = I2C_TIMEOUT;
  while (!(TWCR & _BV(TWINT)) && timeout > 0)
  {
    timeout--;
  }
  if (timeout == 0) {
    TWCR = 0;
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

uint8_t i2c_status() {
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
  uint8_t timeout = I2C_TIMEOUT;
  TWCR = _BV(TWINT)    // Need to be cleared to pass at the next action
         | _BV(TWEN)   // Activates the TWI interface
         | _BV(TWSTO); // Stop condition (End the transmission)
  while (TWCR & _BV(TWSTO) && timeout > 0) {
    timeout--;
  }
  if (timeout == 0) {
    TWCR = 0;
    return I2C_ERROR_TIMEOUT;
  }
  return I2C_ERROR_OK;
}

i2c_error_t i2c_write_address(uint8_t address) {

  TWDR = (address << 1) | TW_WRITE; // Load the address into the data register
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
  TWDR = (address << 1) | TW_READ; // Load the address into the data register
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




// Example of usage :

void i2c_example() {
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
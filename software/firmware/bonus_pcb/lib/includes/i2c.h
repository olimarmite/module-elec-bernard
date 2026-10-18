#ifndef I2C_H
#define I2C_H

#include <stdint.h>

/* TWI master (PC0 SCL, PC1 SDA). Every wait has a time-out (~2.5 ms), so a
 * dead bus returns I2C_ERROR_TIMEOUT instead of hanging. Blocking: ~23 us
 * per byte at 400 kHz. */

#define I2C_BDIV_400K 12 // SCL = F_CPU / (16 + 2 * TWBR), prescaler 1 (72 = 100 kHz)

typedef enum : uint8_t {
    I2C_ERROR_OK = 0,
    I2C_ERROR_START_FAILED = 1,
    I2C_ERROR_WRITE_ADDRESS_FAILED = 2,
    I2C_ERROR_WRITE_DATA_FAILED = 3,
    I2C_ERROR_READ_ADDRESS_FAILED = 4,
    I2C_ERROR_TIMEOUT = 5,
} i2c_error_t;

void i2c_init(uint8_t bdiv);
i2c_error_t i2c_wait(void);
uint8_t i2c_status(void);
i2c_error_t i2c_start(void);
i2c_error_t i2c_stop(void);
i2c_error_t i2c_write_address(uint8_t address);
i2c_error_t i2c_write_data(uint8_t data);
i2c_error_t i2c_read_address(uint8_t address);
i2c_error_t i2c_read_ack(uint8_t *data);  // read a byte, ask for more
i2c_error_t i2c_read_nack(uint8_t *data); // read the last byte

uint8_t i2c_ping(uint8_t address); // 1 if a device ACKs its address

#endif

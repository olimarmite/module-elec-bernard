#include <avr/io.h>
#include <util/delay.h>

#include "i2c.h"
#include "uart.h"

#define I2C_BDIV 72 /* 100kHz SCL @ 16MHz, prescaler=1 */

#define TAS_ADDR 0x2C /* confirmed via bus scan - NOT 0x2D */
#define TAS_REG_DIG_VOL_CTRL 0x4C
#define TAS_REG_RESET_CTRL   0x01
#define TAS_REG_DEVICE_CTRL_2 0x03
#define TAS_REG_DIE_ID        0x67

#define TAS_STATE_DEEP_SLEEP 0x00
#define TAS_STATE_HIZ        0x02

#define TAS_PDN_DDR  DDRC
#define TAS_PDN_PORT PORTC
#define TAS_PDN_BIT  PC2

static void jtag_disable(void) {
  /* PC2-PC5 are also the JTAG pins on this chip. If JTAG is enabled,
   * it owns these pins regardless of DDRC/PORTC - this hands them
   * back to normal GPIO. Protected bit: must be written twice. */
  MCUCR |= (1 << JTD);
  MCUCR |= (1 << JTD);
}

static void tas_power_up(void) {
  TAS_PDN_DDR |= (1 << TAS_PDN_BIT);
  TAS_PDN_PORT &= (uint8_t)~(1 << TAS_PDN_BIT); /* hold in shutdown */
  _delay_ms(20);
  TAS_PDN_PORT |= (1 << TAS_PDN_BIT);            /* release */
  _delay_ms(100);                                /* let it settle */
}

static void print_err(const char *label, i2c_error_t err) {
  uart_print(label);
  uart_print(" -> 0x");
  uart_print_hex8((uint8_t)err);
  uart_print("\r\n");
}

/* Write/read round trip on DIG_VOL_CTRL (safe: plain R/W register,
 * no audible effect since I2S isn't running). Proves both I2C
 * directions on real hardware, not just the address-ACK the scan
 * already exercised. */
static void i2c_roundtrip_test(void) {
  uint8_t written = 0xAB;
  uint8_t readback = 0x00;

  uart_print("\r\n--- write/read round-trip on DIG_VOL_CTRL (0x4C) ---\r\n");

  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(TAS_REG_DIG_VOL_CTRL);
  if (err == I2C_ERROR_OK) err = i2c_write_data(written);
  i2c_stop();
  print_err("write phase", err);

  if (err == I2C_ERROR_OK) {
    err = i2c_start(); /* repeated start to switch to read */
    if (err == I2C_ERROR_OK) err = i2c_read_adress(TAS_ADDR); /* SLA+R only - no write_address here */
    if (err == I2C_ERROR_OK) err = i2c_read_nack(&readback);
    i2c_stop();
    print_err("read phase", err);

    uart_print("wrote 0x");
    uart_print_hex8(written);
    uart_print(", read back 0x");
    uart_print_hex8(readback);
    uart_print(readback == written ? "  -> MATCH\r\n" : "  -> MISMATCH\r\n");
  }
}

static i2c_error_t tas_write_reg(uint8_t reg, uint8_t value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_write_data(value);
  i2c_stop();
  return err;
}

static i2c_error_t tas_read_reg(uint8_t reg, uint8_t *value) {
  i2c_error_t err = i2c_start();
  if (err == I2C_ERROR_OK) err = i2c_write_address(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_write_data(reg);
  if (err == I2C_ERROR_OK) err = i2c_start(); /* repeated start */
  if (err == I2C_ERROR_OK) err = i2c_read_adress(TAS_ADDR);
  if (err == I2C_ERROR_OK) err = i2c_read_nack(value);
  i2c_stop();
  return err;
}

static void tas_reset_ctrl_test(void) {
  uart_print("\r\n--- RESET_CTRL self-clear test ---\n");

  i2c_error_t err = tas_write_reg(TAS_REG_RESET_CTRL, 0x11);
  print_err("write RESET_CTRL=0x11", err);

  _delay_ms(5); /* give the reset a moment to complete */

  uint8_t readback = 0xFF;
  err = tas_read_reg(TAS_REG_RESET_CTRL, &readback);
  print_err("read RESET_CTRL", err);
  uart_print("RESET_CTRL now reads 0x");
  uart_print_hex8(readback);
  uart_print(readback == 0x00 ? "  -> self-cleared OK\r\n" : "  -> NOT cleared\r\n");
}

static void tas_state_transition_test(void) {
  uart_print("\r\n--- DEVICE_CTRL_2 state transitions ---\r\n");

  uint8_t readback;
  i2c_error_t err;

  err = tas_write_reg(TAS_REG_DEVICE_CTRL_2, TAS_STATE_DEEP_SLEEP);
  print_err("write DEEP_SLEEP", err);
  err = tas_read_reg(TAS_REG_DEVICE_CTRL_2, &readback);
  uart_print("readback 0x");
  uart_print_hex8(readback);
  uart_print(readback == TAS_STATE_DEEP_SLEEP ? "  -> OK\r\n" : "  -> MISMATCH\r\n");

  err = tas_write_reg(TAS_REG_DEVICE_CTRL_2, TAS_STATE_HIZ);
  print_err("write HIZ", err);
  err = tas_read_reg(TAS_REG_DEVICE_CTRL_2, &readback);
  uart_print("readback 0x");
  uart_print_hex8(readback);
  uart_print(readback == TAS_STATE_HIZ ? "  -> OK\r\n" : "  -> MISMATCH\r\n");
}

static void tas_die_id_test(void) {
  uart_print("\r\n--- DIE_ID read ---\r\n");
  uint8_t id = 0;
  i2c_error_t err = tas_read_reg(TAS_REG_DIE_ID, &id);
  print_err("read DIE_ID", err);
  uart_print("DIE_ID = 0x");
  uart_print_hex8(id);
  uart_print("\r\n");
}

static void i2c_bus_scan(void) {
  uart_print("\r\n--- I2C bus scan ---\r\n");
  uint8_t found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    i2c_error_t err = i2c_start();
    if (err == I2C_ERROR_OK) {
      err = i2c_write_address(addr);
    }
    i2c_stop();

    if (err == I2C_ERROR_OK) {
      uart_print("Found device at 0x");
      uart_print_hex8(addr);
      uart_print("\r\n");
      found++;
    }
  }
  uart_print("--- scan done, ");
  uart_print_hex8(found);
  uart_print(" device(s) found ---\r\n");
}

int main(void) {
  jtag_disable();
  uart_init();
  tas_power_up();
  i2c_init(I2C_BDIV);

  i2c_roundtrip_test();
  tas_reset_ctrl_test();
  tas_state_transition_test();
  tas_die_id_test();
  i2c_bus_scan();

  for (;;) { /* reset to run again */ }
}

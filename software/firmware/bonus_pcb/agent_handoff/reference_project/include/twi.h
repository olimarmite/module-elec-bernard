/*
 * twi.h - minimal bare-metal I2C (TWI) master driver for ATmega1284P.
 *
 * Blocking, polled (no interrupts) - simple and reliable for a control
 * port doing a handful of register writes at startup plus occasional
 * volume/mute changes. SDA/SCL are fixed to PC1/PC0 by the hardware.
 */
#ifndef TWI_H
#define TWI_H

#include <stdint.h>
#include <stdbool.h>

/* Initialise the TWI peripheral for master mode at the given SCL
 * frequency (Hz). Enables the internal pull-ups on SDA/SCL as a
 * convenience; most breakout boards already have their own, having
 * both is harmless. */
void twi_init(uint32_t scl_hz);

/* Write `len` bytes starting at register `reg` to the device at 7-bit
 * address `addr` (i.e. transmits: START, addr+W, reg, data[0..len-1],
 * STOP). Returns true on success (every byte ACKed). */
bool twi_write_bytes(uint8_t addr, uint8_t reg, const uint8_t *data, uint8_t len);

/* Convenience wrapper for a single register write. */
bool twi_write_reg(uint8_t addr, uint8_t reg, uint8_t value);

/* Reads `len` bytes from register `reg` on device `addr` into `data`.
 * Performs a repeated-START (write reg, restart, read). Returns true
 * on success. */
bool twi_read_bytes(uint8_t addr, uint8_t reg, uint8_t *data, uint8_t len);

/* Convenience wrapper for a single register read. */
bool twi_read_reg(uint8_t addr, uint8_t reg, uint8_t *value);

/* Probes address `addr` with a zero-length write (START, addr+W,
 * STOP) and returns true if it ACKs, i.e. something is present at
 * that address. */
bool twi_probe(uint8_t addr);

/* Scans the whole 7-bit address space (0x08..0x77, the range that
 * excludes reserved addresses) and calls `on_found(addr)` for every
 * address that ACKs. Returns the number of devices found. Pass NULL
 * for on_found if you just want the count. */
typedef void (*twi_scan_cb)(uint8_t addr);
uint8_t twi_scan(twi_scan_cb on_found);

#endif /* TWI_H */

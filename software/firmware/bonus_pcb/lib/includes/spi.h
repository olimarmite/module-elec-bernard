#ifndef SPI_H
#define SPI_H

#include <stdint.h>

/* Hardware SPI master, mode 0, MSB first (PB5 MOSI, PB6 MISO, PB7 SCK).
 * PB4 (SS) must stay an output in master mode: it is the SD card CS. */

void spi_init_slow(void); // F_CPU / 128 = 125 kHz (SD card init: <= 400 kHz)
void spi_fast(void);      // F_CPU / 2 = 8 MHz
uint8_t spi_transfer(uint8_t out); // gives up after ~1.5 ms (returns 0xFF)

#endif

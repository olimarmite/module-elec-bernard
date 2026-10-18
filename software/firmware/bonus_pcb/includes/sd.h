#ifndef SD_H
#define SD_H

#include <stdint.h>

/* SD card in SPI mode on the hardware SPI (PB4 CS, PB5 MOSI, PB6 MISO,
 * PB7 SCK), through the second TXS0108E (card side 3.3V). Read only. */

typedef enum {
  SD_OK = 0,
  SD_ERROR_NO_CARD = 1,      // no answer to CMD0 (not inserted, wiring, power)
  SD_ERROR_CMD8 = 2,         // CMD8 echo wrong: not a usable card
  SD_ERROR_INIT_TIMEOUT = 3, // ACMD41 never left idle
  SD_ERROR_CMD = 4,          // a command returned an error (R1 != 0)
  SD_ERROR_DATA_TIMEOUT = 5, // no data token after a read command
  SD_ERROR_DATA_TOKEN = 6,   // data error token instead of 0xFE
} sd_error_t;

typedef enum {
  SD_TYPE_NONE = 0,
  SD_TYPE_SDSC_V1 = 1, // byte addressing
  SD_TYPE_SDSC_V2 = 2, // byte addressing
  SD_TYPE_SDHC = 3,    // block addressing (SDHC / SDXC)
} sd_type_t;

sd_error_t sd_init(void);
extern uint8_t sd_spi_timeouts; // SPI bytes that never completed (should stay 0)
void sd_set_idle(void (*idle)(void));
sd_type_t sd_type(void);
uint8_t sd_last_r1(void);
sd_error_t sd_read_block(uint32_t lba, uint8_t *buf);
sd_error_t sd_read_csd(uint8_t csd[16]);
sd_error_t sd_read_cid(uint8_t cid[16]);
uint32_t sd_capacity_mb(const uint8_t csd[16]);

/* Continuous read from `lba` (CMD18), pulled a few bytes at a time:
 * sd_stream_read() never blocks long (it returns 0 while the card prepares
 * the next block) so the main loop keeps feeding the audio between calls. */
sd_error_t sd_stream_start(uint32_t lba);
int16_t sd_stream_read(uint8_t *buf, uint8_t max); // bytes read, 0 = not ready yet, < 0 = error
void sd_stream_stop(void);

#endif

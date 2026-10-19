#ifndef SD_H
#define SD_H

#include <stdint.h>

/* SD card in SPI mode (spi.h), CS on PB4, through the second TXS0108E
 * (card side 3.3 V). Read only, 512-byte blocks. */

#define SD_BLOCK_SIZE 512

typedef enum : uint8_t {
    SD_OK = 0,
    SD_ERROR_NO_CARD = 1,      // no answer to CMD0 (not inserted, wiring, power)
    SD_ERROR_CMD8 = 2,         // CMD8 echo wrong: not a usable card
    SD_ERROR_INIT_TIMEOUT = 3, // ACMD41 never left idle
    SD_ERROR_CMD = 4,          // a command returned an error (R1 != 0)
    SD_ERROR_DATA_TIMEOUT = 5, // no data token after a read command
    SD_ERROR_DATA_TOKEN = 6,   // data error token instead of 0xFE
} sd_error_t;

typedef enum : uint8_t {
    SD_TYPE_NONE = 0,
    SD_TYPE_SDSC_V1 = 1, // byte addressing
    SD_TYPE_SDSC_V2 = 2, // byte addressing
    SD_TYPE_SDHC = 3,    // block addressing (SDHC / SDXC)
} sd_type_t;

sd_error_t sd_init(void); // blocking, up to ~1 s
sd_type_t sd_type(void);
sd_error_t sd_read_block(uint32_t lba, uint8_t *buffer); // SD_BLOCK_SIZE bytes, blocking ~1 ms
sd_error_t sd_read_csd(uint8_t csd[16]);
uint32_t sd_capacity_mb(const uint8_t csd[16]);

/* Continuous read from `lba` (CMD18), pulled a few bytes at a time: never
 * blocks long (returns 0 while the card prepares the next block), so the
 * main loop keeps the I2S ring full between calls. CS stays low until
 * sd_stream_stop(): no other SD command meanwhile. */
sd_error_t sd_stream_start(uint32_t lba);
int16_t sd_stream_read(uint8_t *buffer, uint8_t max); // bytes read, 0 = not ready yet, < 0 = -sd_error_t
void sd_stream_stop(void);

#endif

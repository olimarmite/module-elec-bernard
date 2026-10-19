#include "sd.h"

#include <avr/io.h>
#include "spi.h"
#include "time.h"

#define SD_CS_PIN PB4

#define CMD0 0    // GO_IDLE_STATE
#define CMD8 8    // SEND_IF_COND
#define CMD9 9    // SEND_CSD
#define CMD16 16  // SET_BLOCKLEN
#define CMD12 12  // STOP_TRANSMISSION
#define CMD17 17  // READ_SINGLE_BLOCK
#define CMD18 18  // READ_MULTIPLE_BLOCK
#define CMD55 55  // APP_CMD
#define CMD58 58  // READ_OCR
#define ACMD41 41 // SD_SEND_OP_COND (after CMD55)

#define R1_IDLE 0x01
#define R1_ILLEGAL 0x04
#define TOKEN_START 0xFE

#define SD_INIT_TIMEOUT 1000 // ms for ACMD41
#define SD_TOKEN_TRIES 50000 // bytes waited for the data token (>= 100 ms)

/* Token wait between two blocks of a stream, in sd_stream_read() calls of
 * 8 bytes (~10 us each). A card answers in well under 1 ms; a removed one
 * reads 0xFF for ever (MISO pulled up): give up after ~150 ms. */
#define SD_STREAM_TOKEN_CALLS 15000

static sd_type_t cardType;
static uint8_t streaming;
static uint16_t blockLeft; // data bytes left in the current block, 0 = waiting for its token
static uint16_t tokenWait;

static void select(void)
{
    PORTB &= ~(1 << SD_CS_PIN);
}

// The card releases MISO on the clock edge after CS goes high
static void deselect(void)
{
    PORTB |= (1 << SD_CS_PIN);
    spi_transfer(0xFF);
}

/* Command frame: 0x40 | cmd, 32-bit argument, CRC (only checked for CMD0
 * and CMD8 in SPI mode). Returns R1 (bit 7 clear) or 0xFF if no answer.
 * CS stays low: the caller reads the rest of the answer, then deselects. */
static uint8_t command(uint8_t cmd, uint32_t arg)
{
    uint8_t crc = cmd == CMD0 ? 0x95 : cmd == CMD8 ? 0x87 : 0x01;
    uint8_t r1 = 0xFF;

    deselect();
    select();
    spi_transfer(0xFF);
    spi_transfer(0x40 | cmd);
    spi_transfer(arg >> 24);
    spi_transfer(arg >> 16);
    spi_transfer(arg >> 8);
    spi_transfer(arg);
    spi_transfer(crc);
    for (uint8_t i = 0; i < 10 && (r1 & 0x80); i++)
    {
        r1 = spi_transfer(0xFF);
    }
    return r1;
}

static uint8_t app_command(uint8_t acmd, uint32_t arg)
{
    command(CMD55, 0);
    return command(acmd, arg);
}

// Data start token, `len` bytes, 2 CRC bytes (ignored), then deselect
static sd_error_t read_data(uint8_t *buffer, uint16_t len)
{
    uint8_t token = 0xFF;

    for (uint16_t i = 0; i < SD_TOKEN_TRIES && token == 0xFF; i++)
    {
        token = spi_transfer(0xFF);
    }
    if (token != TOKEN_START)
    {
        deselect();
        return token == 0xFF ? SD_ERROR_DATA_TIMEOUT : SD_ERROR_DATA_TOKEN;
    }
    for (uint16_t i = 0; i < len; i++)
    {
        buffer[i] = spi_transfer(0xFF);
    }
    spi_transfer(0xFF);
    spi_transfer(0xFF);
    deselect();
    return SD_OK;
}

static sd_error_t fail(sd_error_t error)
{
    deselect();
    return error;
}

/* SPI mode init (SD Physical Layer Simplified Spec 7.2.1):
 * >= 74 clocks with CS high, CMD0 -> idle, CMD8 (v2 cards echo 0x1AA),
 * ACMD41 until ready (HCS for v2), CMD58: CCS bit = block addressing. */
sd_error_t sd_init(void)
{
    uint8_t answer[4];
    uint8_t r1 = 0xFF;
    uint8_t v2 = 0;

    cardType = SD_TYPE_NONE;
    PORTB |= (1 << SD_CS_PIN);
    spi_init_slow();
    for (uint8_t i = 0; i < 10; i++)
    {
        spi_transfer(0xFF); // 80 clocks, CS high
    }

    for (uint8_t i = 0; i < 10 && r1 != R1_IDLE; i++)
    {
        r1 = command(CMD0, 0);
    }
    if (r1 != R1_IDLE)
    {
        return fail(SD_ERROR_NO_CARD);
    }

    if (!(command(CMD8, 0x1AA) & R1_ILLEGAL))
    {
        for (uint8_t i = 0; i < 4; i++)
        {
            answer[i] = spi_transfer(0xFF); // R7: echo of 0x1AA
        }
        if (answer[2] != 0x01 || answer[3] != 0xAA)
        {
            return fail(SD_ERROR_CMD8);
        }
        v2 = 1;
    }

    uint16_t start = millis();
    do
    {
        r1 = app_command(ACMD41, v2 ? 0x40000000UL : 0);
    } while (r1 != 0 && millis_since(start) < SD_INIT_TIMEOUT);
    if (r1 != 0)
    {
        return fail(SD_ERROR_INIT_TIMEOUT);
    }

    cardType = SD_TYPE_SDSC_V1;
    if (v2)
    {
        if (command(CMD58, 0) != 0)
        {
            return fail(SD_ERROR_CMD);
        }
        for (uint8_t i = 0; i < 4; i++)
        {
            answer[i] = spi_transfer(0xFF); // OCR
        }
        cardType = (answer[0] & 0x40) ? SD_TYPE_SDHC : SD_TYPE_SDSC_V2;
    }
    if (cardType != SD_TYPE_SDHC && command(CMD16, SD_BLOCK_SIZE) != 0)
    {
        return fail(SD_ERROR_CMD);
    }
    deselect();
    spi_fast();
    return SD_OK;
}

sd_type_t sd_type(void)
{
    return cardType;
}

sd_error_t sd_read_block(uint32_t lba, uint8_t *buffer)
{
    uint32_t address = cardType == SD_TYPE_SDHC ? lba : lba * SD_BLOCK_SIZE;

    if (command(CMD17, address) != 0)
    {
        return fail(SD_ERROR_CMD);
    }
    return read_data(buffer, SD_BLOCK_SIZE);
}

sd_error_t sd_read_csd(uint8_t csd[16])
{
    if (command(CMD9, 0) != 0)
    {
        return fail(SD_ERROR_CMD);
    }
    return read_data(csd, 16);
}

/* CSD v2 (SDHC / SDXC): (C_SIZE + 1) * 512 KiB, C_SIZE = bits 69..48.
 * CSD v1: (C_SIZE + 1) * 2^(C_SIZE_MULT + 2) * 2^READ_BL_LEN bytes. */
uint32_t sd_capacity_mb(const uint8_t csd[16])
{
    if ((csd[0] >> 6) == 1)
    {
        uint32_t size = ((uint32_t)(csd[7] & 0x3F) << 16) | ((uint32_t)csd[8] << 8) | csd[9];
        return (size + 1) / 2;
    }
    uint8_t blockLenBits = csd[5] & 0x0F;
    uint16_t size = ((uint16_t)(csd[6] & 0x03) << 10) | ((uint16_t)csd[7] << 2) | (csd[8] >> 6);
    uint8_t mult = ((csd[9] & 0x03) << 1) | (csd[10] >> 7);
    uint32_t blocks = (uint32_t)(size + 1) << (mult + 2);
    return (blocks << blockLenBits) >> 20;
}

/* The card sends [token 0xFE][512 data][2 CRC] again and again until
 * CMD12. */
sd_error_t sd_stream_start(uint32_t lba)
{
    uint32_t address = cardType == SD_TYPE_SDHC ? lba : lba * SD_BLOCK_SIZE;

    if (command(CMD18, address) != 0)
    {
        return fail(SD_ERROR_CMD);
    }
    streaming = 1;
    blockLeft = 0;
    tokenWait = 0;
    return SD_OK;
}

// Between two blocks: looks for the token, 8 bytes per call. 1 when found
static int16_t stream_token(void)
{
    for (uint8_t i = 0; i < 8; i++)
    {
        uint8_t token = spi_transfer(0xFF);

        if (token == TOKEN_START)
        {
            blockLeft = SD_BLOCK_SIZE;
            tokenWait = 0;
            return 1;
        }
        if (token != 0xFF)
        {
            return -SD_ERROR_DATA_TOKEN;
        }
    }
    if (++tokenWait > SD_STREAM_TOKEN_CALLS)
    {
        return -SD_ERROR_DATA_TIMEOUT; // card removed?
    }
    return 0;
}

int16_t sd_stream_read(uint8_t *buffer, uint8_t max)
{
    if (!streaming)
    {
        return -SD_ERROR_CMD;
    }
    if (blockLeft == 0)
    {
        int16_t found = stream_token();
        if (found <= 0)
        {
            return found;
        }
    }

    uint8_t count = blockLeft < max ? blockLeft : max;

    if (count == 0)
    {
        return 0;
    }
    /* Next byte clocked out while the previous one is stored (~20 cycles
     * per byte at 8 MHz). As a master, SPIF always comes: no time-out. */
    SPDR = 0xFF;
    for (uint8_t i = 0; i < count - 1; i++)
    {
        while (!(SPSR & (1 << SPIF)))
        {
        }
        uint8_t byte = SPDR;
        SPDR = 0xFF;
        buffer[i] = byte;
    }
    while (!(SPSR & (1 << SPIF)))
    {
    }
    buffer[count - 1] = SPDR;
    blockLeft -= count;
    if (blockLeft == 0)
    {
        spi_transfer(0xFF); // CRC
        spi_transfer(0xFF);
    }
    return count;
}

/* CMD12 sent raw, CS still low: the card may still be sending data, so the
 * byte after the frame is a stuff byte, then R1, then busy (MISO low) until
 * it is ready again. */
void sd_stream_stop(void)
{
    uint8_t r1 = 0xFF;

    if (!streaming)
    {
        return;
    }
    streaming = 0;
    spi_transfer(0x40 | CMD12);
    for (uint8_t i = 0; i < 4; i++)
    {
        spi_transfer(0);
    }
    spi_transfer(0x01);
    spi_transfer(0xFF); // stuff byte
    for (uint8_t i = 0; i < 10 && (r1 & 0x80); i++)
    {
        r1 = spi_transfer(0xFF);
    }
    for (uint16_t i = 0; i < SD_TOKEN_TRIES && spi_transfer(0xFF) != 0xFF; i++)
    {
    }
    deselect();
}

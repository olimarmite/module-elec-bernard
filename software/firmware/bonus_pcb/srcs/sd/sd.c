#include "sd.h"

#include <avr/io.h>
#include <util/delay.h>

#define SD_CS_PORT PORTB
#define SD_CS_DDR  DDRB
#define SD_CS_BIT  PB4 // also SS: must be an output for SPI master mode

#define CMD0   0  // GO_IDLE_STATE
#define CMD8   8  // SEND_IF_COND
#define CMD9   9  // SEND_CSD
#define CMD10  10 // SEND_CID
#define CMD16  16 // SET_BLOCKLEN
#define CMD12  12 // STOP_TRANSMISSION
#define CMD17  17 // READ_SINGLE_BLOCK
#define CMD18  18 // READ_MULTIPLE_BLOCK
#define CMD55  55 // APP_CMD
#define CMD58  58 // READ_OCR
#define ACMD41 41 // SD_SEND_OP_COND (after CMD55)

#define R1_IDLE      0x01
#define R1_ILLEGAL   0x04
#define TOKEN_START  0xFE

static sd_type_t card_type;
static uint8_t last_r1;
static void (*idle_hook)(void); // keeps the audio fed during long waits (NULL at boot)

// Called often during the waits and data loops of blocking operations
void sd_set_idle(void (*idle)(void)) {
  idle_hook = idle;
}

static void run_idle(void) {
  if (idle_hook) {
    idle_hook();
  }
}

static void cs_low(void) {
  SD_CS_PORT &= (uint8_t)~_BV(SD_CS_BIT);
}

static void cs_high(void) {
  SD_CS_PORT |= _BV(SD_CS_BIT);
}

/* An SPI byte takes 2 us at 8 MHz, 64 us at 125 kHz. SPIF never coming
 * would hang the board: give up after ~1.5 ms, counted for the console. */
uint8_t sd_spi_timeouts;

static void spi_wait(void) {
  for (uint16_t i = 0; !(SPSR & _BV(SPIF)); i++) {
    if (i == 4000) {
      if (sd_spi_timeouts < 255) {
        sd_spi_timeouts++;
      }
      return;
    }
  }
}

static uint8_t spi_xfer(uint8_t out) {
  SPDR = out;
  spi_wait();
  return SPDR;
}

static void spi_init_slow(void) {
  DDRB |= _BV(PB5) | _BV(PB7) | _BV(SD_CS_BIT); // MOSI, SCK, CS outputs
  DDRB &= (uint8_t)~_BV(PB6);                    // MISO input
  cs_high();
  SPCR = _BV(SPE) | _BV(MSTR) | _BV(SPR1) | _BV(SPR0); // mode 0, F_CPU/128 = 125kHz (init: <= 400kHz)
  SPSR = 0;
}

static void spi_fast(void) {
  SPCR = _BV(SPE) | _BV(MSTR); // F_CPU/2 = 8MHz with SPI2X
  SPSR = _BV(SPI2X);
}

// Card releases the bus after CS goes high on the next clock edge
static void deselect(void) {
  cs_high();
  spi_xfer(0xFF);
}

/* Command frame: 0x40|cmd, 32-bit argument, CRC (only checked for CMD0
 * and CMD8 in SPI mode). Returns R1 (bit 7 clear) or 0xFF on no answer.
 * CS stays low: the caller reads the rest of the answer, then deselects. */
static uint8_t command(uint8_t cmd, uint32_t arg) {
  uint8_t crc = cmd == CMD0 ? 0x95 : cmd == CMD8 ? 0x87 : 0x01;

  deselect();
  cs_low();
  spi_xfer(0xFF);
  spi_xfer((uint8_t)(0x40 | cmd));
  spi_xfer((uint8_t)(arg >> 24));
  spi_xfer((uint8_t)(arg >> 16));
  spi_xfer((uint8_t)(arg >> 8));
  spi_xfer((uint8_t)arg);
  spi_xfer(crc);
  uint8_t r1 = 0xFF;
  for (uint8_t i = 0; i < 10 && (r1 & 0x80); i++) {
    r1 = spi_xfer(0xFF);
  }
  last_r1 = r1;
  return r1;
}

static uint8_t app_command(uint8_t acmd, uint32_t arg) {
  command(CMD55, 0);
  return command(acmd, arg);
}

// Waits for the data start token then reads len bytes (+ 2 CRC bytes ignored)
static sd_error_t read_data(uint8_t *buf, uint16_t len) {
  uint8_t token = 0xFF;
  for (uint16_t i = 0; i < 50000 && token == 0xFF; i++) { // >= 100 ms
    token = spi_xfer(0xFF);
    if ((i & 63) == 63) {
      run_idle();
    }
  }
  if (token == 0xFF) {
    return SD_ERROR_DATA_TIMEOUT;
  }
  if (token != TOKEN_START) {
    return SD_ERROR_DATA_TOKEN;
  }
  for (uint16_t i = 0; i < len; i++) {
    buf[i] = spi_xfer(0xFF);
    if ((i & 63) == 63) {
      run_idle(); // 64 bytes at 8MHz ~ 0.1 ms, the I2S ring holds 1.5 ms
    }
  }
  spi_xfer(0xFF); // CRC
  spi_xfer(0xFF);
  return SD_OK;
}

/* SPI mode init (SD Physical Layer Simplified Spec, 7.2.1):
 * >= 74 clocks with CS high, CMD0 -> idle, CMD8 (v2 cards echo 0x1AA),
 * ACMD41 until ready (HCS set for v2), CMD58 CCS bit = block addressing. */
sd_error_t sd_init(void) {
  uint8_t ocr[4];

  card_type = SD_TYPE_NONE;
  spi_init_slow();
  _delay_ms(5); // card power-up
  for (uint8_t i = 0; i < 10; i++) {
    spi_xfer(0xFF); // 80 clocks, CS high
  }

  uint8_t r1 = 0xFF;
  for (uint8_t i = 0; i < 10 && r1 != R1_IDLE; i++) {
    r1 = command(CMD0, 0);
  }
  if (r1 != R1_IDLE) {
    deselect();
    return SD_ERROR_NO_CARD;
  }

  uint8_t v2 = 0;
  r1 = command(CMD8, 0x1AA);
  if (!(r1 & R1_ILLEGAL)) {
    for (uint8_t i = 0; i < 4; i++) {
      ocr[i] = spi_xfer(0xFF); // R7
    }
    if (ocr[2] != 0x01 || ocr[3] != 0xAA) {
      deselect();
      return SD_ERROR_CMD8;
    }
    v2 = 1;
  }

  r1 = 0xFF;
  for (uint16_t i = 0; i < 300 && r1 != 0; i++) { // ~1 s max: 2 commands at 125 kHz (~2.2 ms) + 1 ms
    r1 = app_command(ACMD41, v2 ? 0x40000000UL : 0);
    _delay_ms(1);
  }
  if (r1 != 0) {
    deselect();
    return SD_ERROR_INIT_TIMEOUT;
  }

  card_type = SD_TYPE_SDSC_V1;
  if (v2) {
    if (command(CMD58, 0) != 0) {
      deselect();
      return SD_ERROR_CMD;
    }
    for (uint8_t i = 0; i < 4; i++) {
      ocr[i] = spi_xfer(0xFF);
    }
    card_type = (ocr[0] & 0x40) ? SD_TYPE_SDHC : SD_TYPE_SDSC_V2; // CCS
  }
  if (card_type != SD_TYPE_SDHC && command(CMD16, 512) != 0) {
    deselect();
    return SD_ERROR_CMD;
  }
  deselect();
  spi_fast();
  return SD_OK;
}

sd_type_t sd_type(void) {
  return card_type;
}

uint8_t sd_last_r1(void) {
  return last_r1;
}

static sd_error_t read_register(uint8_t cmd, uint8_t out[16]) {
  if (command(cmd, 0) != 0) {
    deselect();
    return SD_ERROR_CMD;
  }
  sd_error_t err = read_data(out, 16);
  deselect();
  return err;
}

sd_error_t sd_read_csd(uint8_t csd[16]) {
  return read_register(CMD9, csd);
}

sd_error_t sd_read_cid(uint8_t cid[16]) {
  return read_register(CMD10, cid);
}

sd_error_t sd_read_block(uint32_t lba, uint8_t *buf) {
  uint32_t addr = card_type == SD_TYPE_SDHC ? lba : lba * 512UL;

  if (command(CMD17, addr) != 0) {
    deselect();
    return SD_ERROR_CMD;
  }
  sd_error_t err = read_data(buf, 512);
  deselect();
  return err;
}

/* CSD v2 (SDHC/SDXC): (C_SIZE + 1) * 512 KiB, C_SIZE = bits 69..48.
 * CSD v1: (C_SIZE + 1) * 2^(C_SIZE_MULT + 2) * 2^READ_BL_LEN bytes. */
uint32_t sd_capacity_mb(const uint8_t csd[16]) {
  if ((csd[0] >> 6) == 1) {
    uint32_t c_size = ((uint32_t)(csd[7] & 0x3F) << 16) | ((uint32_t)csd[8] << 8) | csd[9];
    return (c_size + 1) / 2;
  }
  uint8_t read_bl_len = csd[5] & 0x0F;
  uint16_t c_size = (uint16_t)(((uint16_t)(csd[6] & 0x03) << 10) | ((uint16_t)csd[7] << 2) | (csd[8] >> 6));
  uint8_t mult = (uint8_t)(((csd[9] & 0x03) << 1) | (csd[10] >> 7));
  uint32_t blocks = (uint32_t)(c_size + 1) << (mult + 2);
  return (blocks << read_bl_len) >> 20;
}

/* ---- continuous read (CMD18) ---------------------------------------------
 * The card sends: [token 0xFE][512 data][2 CRC] repeated until CMD12. */
static uint16_t block_left; // data bytes left in the current block, 0 = waiting for a token
static uint8_t streaming;
/* Token wait between blocks, in calls of 8 SPI bytes (~10 us each). A card
 * answers in well under 1 ms; a removed one reads 0xFF for ever (MISO
 * pulled up): give up after ~150 ms. */
#define TOKEN_WAIT_MAX 15000
static uint16_t token_wait;

sd_error_t sd_stream_start(uint32_t lba) {
  uint32_t addr = card_type == SD_TYPE_SDHC ? lba : lba * 512UL;

  if (command(CMD18, addr) != 0) {
    deselect();
    return SD_ERROR_CMD;
  }
  block_left = 0;
  token_wait = 0;
  streaming = 1;
  return SD_OK; // CS stays low while streaming
}

int16_t sd_stream_read(uint8_t *buf, uint8_t max) {
  if (!streaming) {
    return -SD_ERROR_CMD;
  }
  if (block_left == 0) { // between blocks: look for the next token a few bytes at a time
    for (uint8_t i = 0; i < 8; i++) {
      uint8_t token = spi_xfer(0xFF);
      if (token == TOKEN_START) {
        block_left = 512;
        break;
      }
      if (token != 0xFF) {
        return -SD_ERROR_DATA_TOKEN;
      }
    }
    if (block_left == 0) {
      if (++token_wait > TOKEN_WAIT_MAX) {
        return -SD_ERROR_DATA_TIMEOUT; // card removed?
      }
      return 0; // not ready yet, try again next call
    }
    token_wait = 0;
  }
  uint8_t n = block_left < max ? (uint8_t)block_left : max;
  if (n == 0) {
    return 0;
  }
  // next byte clocked out while the previous one is stored: ~20 cycles/byte at 8MHz SPI
  SPDR = 0xFF;
  for (uint8_t i = 0; i < (uint8_t)(n - 1); i++) {
    spi_wait();
    uint8_t b = SPDR;
    SPDR = 0xFF;
    buf[i] = b;
  }
  spi_wait();
  buf[n - 1] = SPDR;
  block_left -= n;
  if (block_left == 0) {
    spi_xfer(0xFF); // CRC
    spi_xfer(0xFF);
  }
  return n;
}

/* CMD12 sent raw, CS still low: the card may still be clocking data out,
 * so the byte after the frame is a stuff byte (often data), then R1, then
 * busy (MISO low) until it is ready again. */
void sd_stream_stop(void) {
  if (!streaming) {
    return;
  }
  streaming = 0;
  spi_xfer((uint8_t)(0x40 | CMD12));
  for (uint8_t i = 0; i < 4; i++) {
    spi_xfer(0);
  }
  spi_xfer(0x01);
  spi_xfer(0xFF); // stuff byte
  uint8_t r1 = 0xFF;
  for (uint8_t i = 0; i < 10 && (r1 & 0x80); i++) {
    r1 = spi_xfer(0xFF);
  }
  last_r1 = r1;
  for (uint16_t i = 0; i < 50000 && spi_xfer(0xFF) != 0xFF; i++) {
    if ((i & 63) == 63) {
      run_idle();
    }
  }
  deselect();
}

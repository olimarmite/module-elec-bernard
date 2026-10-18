#include "twi.h"
#include "config.h"

#include <avr/io.h>
#include <util/twi.h>   /* TW_* status codes */

/* Generous timeout so a stuck bus (SDA held low by a confused slave)
 * can't hang the firmware forever - we just give up and report
 * failure instead of spinning. Loop count, not real time. */
#define TWI_TIMEOUT_LOOPS 20000UL

static bool twi_wait_int(void)
{
    uint32_t timeout = TWI_TIMEOUT_LOOPS;
    while (!(TWCR & (1 << TWINT))) {
        if (--timeout == 0) {
            return false;
        }
    }
    return true;
}

static uint8_t twi_status(void)
{
    return TWSR & 0xF8; /* mask off the prescaler bits */
}

static bool twi_start(void)
{
    TWCR = (1 << TWINT) | (1 << TWSTA) | (1 << TWEN);
    if (!twi_wait_int()) return false;
    uint8_t st = twi_status();
    return (st == TW_START) || (st == TW_REP_START);
}

static void twi_stop(void)
{
    TWCR = (1 << TWINT) | (1 << TWSTO) | (1 << TWEN);
    /* TWSTO clears itself once STOP has been sent; wait briefly so we
     * don't immediately re-START on top of it. */
    uint32_t timeout = TWI_TIMEOUT_LOOPS;
    while ((TWCR & (1 << TWSTO)) && --timeout) {
        /* spin */
    }
}

static bool twi_send_addr(uint8_t addr, uint8_t rw)
{
    TWDR = (uint8_t)((addr << 1) | rw);
    TWCR = (1 << TWINT) | (1 << TWEN);
    if (!twi_wait_int()) return false;
    uint8_t st = twi_status();
    return (st == TW_MT_SLA_ACK) || (st == TW_MR_SLA_ACK);
}

static bool twi_send_byte(uint8_t data)
{
    TWDR = data;
    TWCR = (1 << TWINT) | (1 << TWEN);
    if (!twi_wait_int()) return false;
    return twi_status() == TW_MT_DATA_ACK;
}

static bool twi_read_byte(uint8_t *data, bool ack)
{
    TWCR = (1 << TWINT) | (1 << TWEN) | (ack ? (1 << TWEA) : 0);
    if (!twi_wait_int()) return false;
    uint8_t st = twi_status();
    *data = TWDR;
    return ack ? (st == TW_MR_DATA_ACK) : (st == TW_MR_DATA_NACK);
}

void twi_init(uint32_t scl_hz)
{
    /* Enable internal pull-ups on SDA (PC1) / SCL (PC0). Harmless if
     * the board already has its own external pull-ups. */
    PORTC |= (1 << PC0) | (1 << PC1);

    TWSR = 0x00; /* prescaler = 1 */
    /* SCL freq = F_CPU / (16 + 2*TWBR*prescaler) */
    uint32_t twbr = ((F_CPU / scl_hz) - 16UL) / 2UL;
    TWBR = (uint8_t)twbr;
    TWCR = (1 << TWEN);
}

bool twi_write_bytes(uint8_t addr, uint8_t reg, const uint8_t *data, uint8_t len)
{
    bool ok = twi_start();
    ok = ok && twi_send_addr(addr, TW_WRITE);
    ok = ok && twi_send_byte(reg);
    for (uint8_t i = 0; ok && i < len; i++) {
        ok = twi_send_byte(data[i]);
    }
    twi_stop();
    return ok;
}

bool twi_write_reg(uint8_t addr, uint8_t reg, uint8_t value)
{
    return twi_write_bytes(addr, reg, &value, 1);
}

bool twi_read_bytes(uint8_t addr, uint8_t reg, uint8_t *data, uint8_t len)
{
    if (len == 0) return true;

    bool ok = twi_start();
    ok = ok && twi_send_addr(addr, TW_WRITE);
    ok = ok && twi_send_byte(reg);
    ok = ok && twi_start(); /* repeated start */
    ok = ok && twi_send_addr(addr, TW_READ);
    for (uint8_t i = 0; ok && i < len; i++) {
        bool last = (i == (uint8_t)(len - 1));
        ok = twi_read_byte(&data[i], !last);
    }
    twi_stop();
    return ok;
}

bool twi_read_reg(uint8_t addr, uint8_t reg, uint8_t *value)
{
    return twi_read_bytes(addr, reg, value, 1);
}

bool twi_probe(uint8_t addr)
{
    bool ok = twi_start();
    ok = ok && twi_send_addr(addr, TW_WRITE);
    twi_stop();
    return ok;
}

uint8_t twi_scan(twi_scan_cb on_found)
{
    uint8_t found = 0;
    for (uint8_t addr = 0x08; addr <= 0x77; addr++) {
        if (twi_probe(addr)) {
            found++;
            if (on_found) on_found(addr);
        }
    }
    return found;
}

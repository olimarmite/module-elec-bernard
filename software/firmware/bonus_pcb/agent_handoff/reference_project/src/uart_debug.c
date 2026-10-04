#include "uart_debug.h"
#include "config.h"

#include <avr/io.h>
#include <avr/pgmspace.h>

void uart_debug_init(uint32_t baud)
{
    uint16_t ubrr = (uint16_t)((F_CPU / (16UL * baud)) - 1UL);
    UBRR1H = (uint8_t)(ubrr >> 8);
    UBRR1L = (uint8_t)(ubrr & 0xFF);
    UCSR1B = (1 << TXEN1);                 /* TX only */
    UCSR1C = (1 << UCSZ11) | (1 << UCSZ10); /* 8N1, async (UMSEL1=00) */
}

void uart_debug_putc(char c)
{
    while (!(UCSR1A & (1 << UDRE1))) {
        /* wait for the transmit buffer to be free */
    }
    UDR1 = (uint8_t)c;
}

void uart_debug_puts(const char *s)
{
    while (*s) {
        if (*s == '\n') uart_debug_putc('\r');
        uart_debug_putc(*s++);
    }
}

void uart_debug_puts_P(const char *s)
{
    char c;
    while ((c = pgm_read_byte(s++))) {
        if (c == '\n') uart_debug_putc('\r');
        uart_debug_putc(c);
    }
}

static char nibble_to_hex(uint8_t n)
{
    return (n < 10) ? (char)('0' + n) : (char)('A' + (n - 10));
}

void uart_debug_hex8(uint8_t v)
{
    uart_debug_putc(nibble_to_hex((uint8_t)(v >> 4)));
    uart_debug_putc(nibble_to_hex((uint8_t)(v & 0x0F)));
}

void uart_debug_u16(uint16_t v)
{
    char buf[6];
    uint8_t i = 0;
    if (v == 0) {
        uart_debug_putc('0');
        return;
    }
    while (v > 0 && i < sizeof(buf)) {
        buf[i++] = (char)('0' + (v % 10));
        v /= 10;
    }
    while (i > 0) {
        uart_debug_putc(buf[--i]);
    }
}

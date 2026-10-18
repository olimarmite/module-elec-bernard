/*
 * uart_debug.h - simple polled TX-only driver for USART1, used purely
 * as a debug console (115200/38400-style logging to a USB-serial
 * adapter or your programmer's serial monitor).
 *
 * Deliberately kept separate from USART0, which is dedicated to
 * generating the I2S bitstream - never touch USART0 registers from
 * here.
 *
 * Pins: TXD1 = PD3, RXD1 = PD2 (RX not used/enabled).
 */
#ifndef UART_DEBUG_H
#define UART_DEBUG_H

#include <stdint.h>

void uart_debug_init(uint32_t baud);
void uart_debug_putc(char c);
void uart_debug_puts(const char *s);
void uart_debug_puts_P(const char *s); /* string literal in flash, use PSTR() */
void uart_debug_hex8(uint8_t v);
void uart_debug_u16(uint16_t v);

#endif /* UART_DEBUG_H */

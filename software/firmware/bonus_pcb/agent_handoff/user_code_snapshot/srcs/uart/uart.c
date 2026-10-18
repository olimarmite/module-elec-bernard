#include "uart.h"

#include <avr/io.h>

/* USART0 (PD0=RXD0, PD1=TXD0) - the same UART your bootloader/adapter
 * already uses on /dev/ttyUSB0. If your board wires the serial adapter
 * to USART1 (PD2/PD3) instead, swap every UCSR0x/UBRR0x/UDR0 below for
 * the _1 register names - the logic is identical, only the register
 * names change. */

#define BAUD 115200
#include <util/setbaud.h>

void uart_init(void) {
  UBRR0H = UBRRH_VALUE;
  UBRR0L = UBRRL_VALUE;
#if USE_2X
  UCSR0A |= (1 << U2X0);
#else
  UCSR0A &= (uint8_t)~(1 << U2X0);
#endif
  UCSR0B = (1 << TXEN0);           /* transmit only, for this test */
  UCSR0C = (1 << UCSZ01) | (1 << UCSZ00); /* 8 data bits, no parity, 1 stop */
}

void uart_putc(char c) {
  while (!(UCSR0A & (1 << UDRE0)))
    ;
  UDR0 = (uint8_t)c;
}

void uart_print(const char *s) {
  while (*s) {
    uart_putc(*s++);
  }
}

static char nibble_to_hex(uint8_t n) {
  return (char)(n < 10 ? ('0' + n) : ('A' + (n - 10)));
}

void uart_print_hex8(uint8_t v) {
  uart_putc(nibble_to_hex((uint8_t)(v >> 4)));
  uart_putc(nibble_to_hex((uint8_t)(v & 0x0F)));
}

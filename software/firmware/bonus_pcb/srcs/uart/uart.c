#include "uart.h"

#include <avr/io.h>

/* Console on USART0 (PD0=RXD0, PD1=TXD0), the same UART the bootloader
 * and the USB adapter use. USART1 is the I2S engine, so they never fight.
 * The receiver is enabled by stream_init() when audio comes from the PC.
 * Default 500kbaud: exact at 16MHz and clean on the CP2102, enough for
 * mu-law audio. 1Mbaud (s16 audio) is exact too but needs e.g. a CH340. */

#ifndef UART_BAUD
#define UART_BAUD 500000
#endif
#ifndef UART_CONSOLE
#define UART_CONSOLE 1 // 0: USART0 is the link to the main board (link.h), no text goes out
#endif
#define BAUD UART_BAUD
#define BAUD_TOL 3 // 115200 has 2.12% error at 16MHz, readable in practice
#include <util/setbaud.h>

void uart_init(void) {
  if (!UART_CONSOLE) {
    return;
  }
  UBRR0H = UBRRH_VALUE;
  UBRR0L = UBRRL_VALUE;
#if USE_2X
  UCSR0A |= (1 << U2X0);
#else
  UCSR0A &= (uint8_t)~(1 << U2X0);
#endif
  UCSR0B = (1 << TXEN0);
  UCSR0C = (1 << UCSZ01) | (1 << UCSZ00); /* 8 data bits, no parity, 1 stop */
}

void uart_putc(char c) {
  if (!UART_CONSOLE) {
    return;
  }
  while (!(UCSR0A & (1 << UDRE0)))
    ;
  UDR0 = (uint8_t)c;
}

void uart_print(const char *s) {
  while (*s) {
    uart_putc(*s++);
  }
}

void uart_print_P(const char *s) {
  char c;
  while ((c = (char)pgm_read_byte(s++)) != 0) {
    uart_putc(c);
  }
}

static char nibble_to_hex(uint8_t n) {
  return (char)(n < 10 ? ('0' + n) : ('A' + (n - 10)));
}

void uart_print_hex8(uint8_t v) {
  uart_putc(nibble_to_hex((uint8_t)(v >> 4)));
  uart_putc(nibble_to_hex((uint8_t)(v & 0x0F)));
}

void uart_print_hex16(uint16_t v) {
  uart_print_hex8((uint8_t)(v >> 8));
  uart_print_hex8((uint8_t)v);
}

void uart_print_udec(uint16_t v) {
  char buf[5];
  uint8_t len = 0;

  do {
    buf[len++] = (char)('0' + (v % 10));
    v /= 10;
  } while (v);
  while (len) {
    uart_putc(buf[--len]);
  }
}

void uart_print_dec(int16_t v) {
  if (v < 0) {
    uart_putc('-');
    uart_print_udec((uint16_t)-v);
    return;
  }
  uart_print_udec((uint16_t)v);
}

/* Blocking prints take ~87us per char at 115200 and would starve the
 * I2S ring (63 frames = 1.5ms). The queue is drained one char per
 * uart_service() call. Text that does not fit is dropped. */
static char tx_queue[256]; // power of 2, indexes wrap with the mask
static uint8_t tx_head;
static uint8_t tx_tail;

static void queue_putc(char c) {
  if (!UART_CONSOLE) {
    return;
  }
  uint8_t next = (uint8_t)((tx_head + 1) & (sizeof(tx_queue) - 1));
  if (next != tx_tail) {
    tx_queue[tx_head] = c;
    tx_head = next;
  }
}

uint8_t uart_queue_space(void) {
  return (uint8_t)(tx_tail - tx_head - 1);
}

// Raw byte (binary allowed), for the stream flow messages
void uart_queue_byte(uint8_t b) {
  queue_putc((char)b);
}

void uart_queue(const char *s) {
  while (*s) {
    queue_putc(*s++);
  }
}

void uart_queue_P(const char *s) {
  char c;
  while ((c = (char)pgm_read_byte(s++)) != 0) {
    queue_putc(c);
  }
}

void uart_queue_hex8(uint8_t v) {
  queue_putc(nibble_to_hex((uint8_t)(v >> 4)));
  queue_putc(nibble_to_hex((uint8_t)(v & 0x0F)));
}

void uart_queue_udec(uint16_t v) {
  char buf[5];
  uint8_t len = 0;

  do {
    buf[len++] = (char)('0' + (v % 10));
    v /= 10;
  } while (v);
  while (len) {
    queue_putc(buf[--len]);
  }
}

void uart_service(void) {
  if (!UART_CONSOLE) {
    return;
  }
  if (tx_tail != tx_head && (UCSR0A & (1 << UDRE0))) {
    UDR0 = (uint8_t)tx_queue[tx_tail];
    tx_tail = (uint8_t)((tx_tail + 1) & (sizeof(tx_queue) - 1));
  }
}

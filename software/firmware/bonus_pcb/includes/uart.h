#ifndef UART_H
#define UART_H

#include <avr/pgmspace.h>
#include <stdint.h>

/* *_P take a string in flash: uart_print_P(PSTR("text")). Literals passed
 * to the plain versions are copied to RAM at boot, keep those for RAM data. */

void uart_init(void);
void uart_putc(char c);
void uart_print(const char *s);
void uart_print_P(const char *s);
void uart_print_hex8(uint8_t v);
void uart_print_hex16(uint16_t v);
void uart_print_udec(uint16_t v);
void uart_print_dec(int16_t v);

// Non-blocking output for the audio loop: queue text, call uart_service() often
void uart_queue(const char *s);
void uart_queue_P(const char *s);
void uart_queue_byte(uint8_t b);
uint8_t uart_queue_space(void);
void uart_queue_hex8(uint8_t v);
void uart_queue_udec(uint16_t v);
void uart_service(void);

#endif

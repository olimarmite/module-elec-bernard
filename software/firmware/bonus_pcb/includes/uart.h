#ifndef UART_H
#define UART_H

#include <stdint.h>

void uart_init(void);
void uart_putc(char c);
void uart_print(const char *s);
void uart_print_hex8(uint8_t v);
void uart_print_hex16(uint16_t v);
void uart_print_udec(uint16_t v);
void uart_print_dec(int16_t v);

// Non-blocking output for the audio loop: queue text, call uart_service() often
void uart_queue(const char *s);
void uart_queue_byte(uint8_t b);
uint8_t uart_queue_space(void);
void uart_queue_hex8(uint8_t v);
void uart_queue_udec(uint16_t v);
void uart_service(void);

#endif

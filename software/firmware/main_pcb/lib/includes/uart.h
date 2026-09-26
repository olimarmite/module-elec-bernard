#ifndef UART_H
# define UART_H

#include <avr/io.h>

#define BAUD 115200
#define MYUBRR F_CPU / 16 / BAUD

void uart_init(unsigned int ubrr);
void uart_tx(char c);
char uart_rx(void);
void uart_printstr(const char *str);
uint8_t uart_has_received_data();


// Utils
void uart_print_byte_binary(uint8_t data);
void uart_print_signed_nbr(int16_t nbr);
void uart_print_nbr(uint32_t nbr);

#endif
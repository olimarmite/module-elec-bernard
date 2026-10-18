#include "uart.h"

#include <avr/io.h>

void uart_init(uint32_t baud)
{
    uint16_t ubrr = F_CPU / 16 / baud - 1;

    UBRR0H = (uint8_t)(ubrr >> 8);
    UBRR0L = (uint8_t)ubrr;
    UCSR0A = 0;
    UCSR0B = (1 << RXEN0) | (1 << TXEN0);
    UCSR0C = (1 << UCSZ00) | (1 << UCSZ01); // 8N1
}

uint8_t uart_can_tx(void)
{
    return (UCSR0A & (1 << UDRE0)) != 0;
}

void uart_tx(uint8_t data)
{
    UDR0 = data;
}

uint8_t uart_has_rx(void)
{
    return (UCSR0A & (1 << RXC0)) != 0;
}

uint8_t uart_rx(void)
{
    return UDR0;
}

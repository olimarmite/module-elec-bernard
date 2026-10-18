#include "uart.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#define RX_SIZE 32 // power of 2

// Filled by the RX interrupt, emptied by uart_rx()
static volatile uint8_t rxRing[RX_SIZE];
static volatile uint8_t rxHead;
static uint8_t rxTail;

void uart_init(uint32_t baud)
{
    uint16_t ubrr = F_CPU / 16 / baud - 1;

    UBRR0H = (uint8_t)(ubrr >> 8);
    UBRR0L = (uint8_t)ubrr;
    UCSR0A = 0;
    UCSR0B = (1 << RXEN0) | (1 << TXEN0) | (1 << RXCIE0);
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
    return rxTail != rxHead;
}

uint8_t uart_rx(void)
{
    uint8_t data = rxRing[rxTail];

    rxTail = (rxTail + 1) & (RX_SIZE - 1);
    return data;
}

// Not ISR_NOBLOCK: the interrupt stays pending until UDR0 is read, it must
// be read first. Kept to a few instructions. A full ring drops the byte.
ISR(USART0_RX_vect)
{
    uint8_t data = UDR0;
    uint8_t next = (rxHead + 1) & (RX_SIZE - 1);

    if (next != rxTail)
    {
        rxRing[rxHead] = data;
        rxHead = next;
    }
}

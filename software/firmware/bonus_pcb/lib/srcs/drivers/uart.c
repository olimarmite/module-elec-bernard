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

/* The I2S interrupt must write UDR1 within ~96 cycles of its flag (one byte
 * on the wire) or SCLK stops and the data slip against LRCLK for good
 * (white noise over the music, seen 2026-10-19). A plain ISR() kept the
 * interrupts off ~64 cycles (GCC saves 7 registers before the body): too
 * much. ISR_NOBLOCK cannot be used: its sei comes before UDR0 is read, the
 * interrupt would come back at once, without end.
 *
 * So: a naked entry reads UDR0 (clears RXC0), sets interrupts on again
 * (~16 cycles off, lds / sts / push / pop / sei leave SREG alone), then
 * jumps to the body in C, a normal interrupt function (signal: full save,
 * reti). The next byte comes 40 us later: no re-entry meanwhile. */
static volatile uint8_t rxByte;

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wmisspelled-isr" // on purpose: not a vector, jumped to
__attribute__((signal, used)) static void uart_rx_body(void)
{
    uint8_t next = (rxHead + 1) & (RX_SIZE - 1);

    if (next != rxTail) // full: the byte is dropped
    {
        rxRing[rxHead] = rxByte;
        rxHead = next;
    }
}
#pragma GCC diagnostic pop

ISR(USART0_RX_vect, ISR_NAKED)
{
    __asm__ __volatile__(
        "push r24          \n\t"
        "lds  r24, %[udr]  \n\t" // clears RXC0
        "sts  %[byte], r24 \n\t"
        "pop  r24          \n\t"
        "sei               \n\t" // the I2S interrupt may come in from here
        "jmp  uart_rx_body \n\t"
        :
        : [udr] "n"(_SFR_MEM_ADDR(UDR0)),
          [byte] "i"(&rxByte));
}


#include <stdint.h>
# define DDR_USART_3 DDRJ
# define DD_XCK3 DDJ2
# define DD_TXD3 DDJ1
# define DD_RXD3 DDJ0

#include <avr/io.h>

//Init function from ATmega Datasheet
void usart3_init_spim(long baudRate)
{
    UBRR3 = 0;
    /* Setting the XCKn port pin as output, enables master mode. */
    // XCK3_DDR |= (1<<XCK3);
    DDR_USART_3 |= _BV(DD_XCK3) | _BV(DD_TXD3); 
    /* Set MSPI mode of operation and SPI data mode 0. */
    UCSR3C = (1<<UMSEL31)|(1<<UMSEL30)|(0<<UCPOL3); //(0<<UCPHA)
    /* Enable receiver and transmitter. */
    UCSR3B = (1<<RXEN3)|(1<<TXEN3);
    /* Set baud rate. */
    /* IMPORTANT: The Baud Rate must be set after the transmitter is
    enabled */
    // UBRR3 = baud;

    UBRR3 = (F_CPU / (2 * baudRate)) - 1;
}


void usart3_spim_tx(uint8_t data)
{
  /* Wait for empty transmit buffer */
  while (!(UCSR3A & (1 << UDRE3)))
    ;
  /* Put data into buffer, sends the data */
  UDR3 = data;
}

uint8_t usart3_is_transmit_buffer_empty()
{
  return ((UCSR3A & (1 << UDRE3)) != 0);
}
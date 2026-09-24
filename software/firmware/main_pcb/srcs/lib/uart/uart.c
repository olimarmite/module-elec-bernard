#ifndef F_CPU
#define F_CPU 16000000UL
#endif

#include <avr/interrupt.h>
#include <avr/io.h>
#include <util/delay.h>

void uart_init(unsigned int ubrr) {
  /*Set baud rate */
  UBRR0H = (unsigned char)(ubrr >> 8);
  UBRR0L = (unsigned char)ubrr;

  // Enable receiver and transmitter */
  UCSR0B = (1 << RXEN0) | (1 << TXEN0);

  // Table 20-11. UCSZn Bits Settings
  /* Set frame format: 8data, 1stop bit (USBS0) */
  UCSR0C = (0 << USBS0) | (1 << UCSZ00) | (1 << UCSZ01);
}

void uart_tx(char c) {
  /* Wait for empty transmit buffer */
  while (!(UCSR0A & (1 << UDRE0)))
    ;
  /* Put data into buffer, sends the data */
  UDR0 = c;
}

char uart_rx(void) {
  while (!(UCSR0A & (1 << RXC0)))
    ;
  /* Get and return received data from buffer */
  return UDR0;
}

uint8_t uart_has_received_data()
{
  return  ((UCSR0A & (1 << RXC0)) != 0); 
}

void uart_printstr(const char *str) {
  if (!str)
    return;

  while (*str) {
    uart_tx(*str);
    ++str;
  }
}

void uart_print_byte_binary(uint8_t data) {

  uart_printstr("0b");
  uart_tx('0' + ((data & 0b10000000) != 0));
  uart_tx('0' + ((data & 0b01000000) != 0));
  uart_tx('0' + ((data & 0b00100000) != 0));
  uart_tx('0' + ((data & 0b00010000) != 0));
  uart_printstr(".");
  uart_tx('0' + ((data & 0b1000) != 0));
  uart_tx('0' + ((data & 0b0100) != 0));
  uart_tx('0' + ((data & 0b0010) != 0));
  uart_tx('0' + ((data & 0b0001) != 0));
}

void uart_print_nbr(uint32_t nbr) {
  if (nbr < 10)
    uart_tx(nbr % 10 + '0');
  else {
    uart_print_nbr(nbr / 10);
    uart_tx(nbr % 10 + '0');
  }
}

void uart_print_signed_nbr(int16_t nbr) {
  // if (nbr == -2147483648)
  //   return ft_putstr_fd("-2147483648"); //TODO
  if (nbr < 0) {
    uart_tx('-');
    nbr = nbr * -1;
  }
  if (nbr < 10)
    uart_tx(nbr % 10 + '0');
  else {
    uart_print_signed_nbr(nbr / 10);
    uart_tx(nbr % 10 + '0');
  }
}
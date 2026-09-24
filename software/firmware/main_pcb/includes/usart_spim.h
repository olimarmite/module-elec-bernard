#ifndef USART_SPIM_H
# define USART_SPIM_H

#include <avr/io.h>

void usart3_init_spim(long baudRate);
void usart3_spim_tx(uint8_t data);

uint8_t usart3_is_transmit_buffer_empty();


#endif
#ifndef UART_H
#define UART_H

#include <stdint.h>

/* USART0 (J1): the link to the main board. Polled, nothing blocks. */

void uart_init(uint32_t baud);
uint8_t uart_can_tx(void);
void uart_tx(uint8_t data);  // only after uart_can_tx()
uint8_t uart_has_rx(void);
uint8_t uart_rx(void);       // only after uart_has_rx()

#endif

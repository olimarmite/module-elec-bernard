#ifndef BUTTONS_H
# define BUTTONS_H
#include <avr/io.h>
#include "uart.h"


void buttons_init();
uint8_t button_pressed();
#endif
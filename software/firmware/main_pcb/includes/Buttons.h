#ifndef BUTTONS_H
# define BUTTONS_H
#include <avr/io.h>
#include "uart.h"

#define PREV_BTN 1
#define NEXT_BTN 2
#define PAUSE_BTN 3


void buttons_init();
uint8_t buttons_pressed();
void buttons_triger(uint8_t buttons);
#endif
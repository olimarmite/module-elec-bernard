#ifndef SCREEN_H
#define SCREEN_H

#include <avr/io.h>
#include <util/delay.h>
#include "spi.h"

#define Line1 1
#define Line2 21
#define Line3 43

void screen_init();
void actualise_screen();
void screen_print_char(const uint8_t ch, uint8_t XOffset, uint8_t YOffset);
void screen_putstr(const uint8_t *str, uint8_t XOffset, uint8_t YOffset);

#endif
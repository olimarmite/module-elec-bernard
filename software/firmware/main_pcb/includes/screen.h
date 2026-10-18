#ifndef SCREEN_H
#define SCREEN_H

#include <avr/io.h>
#include <util/delay.h>
#include "spi.h"

#define Line1 1
#define Line2 21
#define Line3 43
#define LineStart 28
#define XOffsetDuration 80
#define XOffsetDurationBar 38 
#define XOffsetPlayPause 89
#define Pause 0x7F
#define Play 0x80
#define Progress 0x81
#define MaxCharArtist 30
#define MaxCharTitle 32

void screen_init();
void actualise_screen();
void screen_print_char(const uint8_t ch, uint8_t XOffset, uint8_t YOffset);
void screen_putstr(const char *str, uint8_t XOffset, uint8_t YOffset);

#endif
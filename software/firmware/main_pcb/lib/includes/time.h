#ifndef TIME_H
#define TIME_H

#include <avr/io.h>

void test_timers();
uint16_t seconds();
uint16_t millis();
uint16_t millis_since(uint16_t since);




#endif
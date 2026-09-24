#ifndef TIME_H
#define TIME_H

#include <avr/io.h>

void test_timers();
uint16_t seconds();
uint16_t millis();

void deltaTime_tick();
uint8_t deltaTime_get();


#endif
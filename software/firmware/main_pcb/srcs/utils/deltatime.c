#include <avr/io.h>

#include "time.h"
#include "deltatime.h"

static uint16_t _lastTickTime = 0;
static uint8_t _deltaTime = 1;

uint8_t deltaTime_get()
{
    return _deltaTime;
}

void deltaTime_tick()
{
    uint16_t now = millis();
    _deltaTime = now - _lastTickTime;
    _lastTickTime = now;
}
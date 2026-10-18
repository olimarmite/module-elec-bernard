#include "time.h"

#include <avr/interrupt.h>
#include <avr/io.h>
#include <util/atomic.h>

static volatile uint16_t millisSinceStart;

void time_init(void)
{
    TCCR0A = (1 << WGM01);              // CTC
    TCCR0B = (1 << CS01) | (1 << CS00); // F_CPU / 64: 250 kHz
    OCR0A = F_CPU / 64 / 1000 - 1;      // 1 ms exactly
    TIMSK0 = (1 << OCIE0A);
}

uint16_t millis(void)
{
    uint16_t ms;

    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) // 2 bytes, the ISR could change it in between
    {
        ms = millisSinceStart;
    }
    return ms;
}

uint16_t millis_since(uint16_t since)
{
    return (uint16_t)(millis() - since);
}

// NOBLOCK: interrupts back on at once, the I2S one never waits for this one
ISR(TIMER0_COMPA_vect, ISR_NOBLOCK)
{
    millisSinceStart++;
}

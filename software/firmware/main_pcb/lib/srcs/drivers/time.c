
#include <avr/io.h>
#include <stdint.h>
#include "interrupts.h"
#include "uart.h"

// #define TIMER_0_TICK_PER_SEC

#define SET_BIT(addr, bit_position, value)                                     \
  addr = (addr & ~((value ^ 1) << bit_position)) | (value << bit_position);


uint16_t secondsSinceStart = 0;
uint16_t millisSinceStart = 0;

uint16_t seconds()
{
  return secondsSinceStart;
}

uint16_t millis()
{
  return millisSinceStart;
}

uint16_t millis_since(uint16_t since)
{
  return (uint16_t)(millis() - since);
}

void setup_timer0()
{

  // CTC Mode
  SET_BIT(TCCR0A, WGM00, 0);
  SET_BIT(TCCR0A, WGM01, 1);
  SET_BIT(TCCR0B, WGM02, 0);

  // prescaler
  //  CS12 CS11 CS10 Description
  //  0 0 0 No clock source (Timer/Counter stopped).
  //  0 0 1 clkI/O/1 (No prescaling)
  //  0 1 0 clkI/O/8 (From prescaler)
  //  0 1 1 clkI/O/64 (From prescaler)
  //  1 0 0 clkI/O/256 (From prescaler)
  //  1 0 1 clkI/O/1024 (From prescaler)
  //  1 1 0 External clock source on T1 pin. Clock on falling edge.
  //  1 1 1 External clock source on T1 pin. Clock on rising edge
  SET_BIT(TCCR0B, CS02, 1);
  SET_BIT(TCCR0B, CS01, 0);
  SET_BIT(TCCR0B, CS00, 0);

  TIMSK0 |= _BV(OCIE0A);

  OCR0A = (F_CPU / 256 / 1000);
}

uint16_t count = 0;

// // Timer 0 interrupt
void __attribute__((__signal__, __used__)) TIMER0_COMPA_vect(void)
{
  if (count == 0) {
    ++secondsSinceStart;
  }
  ++millisSinceStart;
  count = (count + 1) % 1000;
}

void test_timers()
{

  ft_sei();
  setup_timer0();
}
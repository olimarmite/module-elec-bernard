#ifndef TIME_H
#define TIME_H

#include <stdint.h>

/* Same API as main_pcb: milliseconds since start, wraps after 65 s, use as
 * differences (millis_since). Timer0 CTC, 1 ms interrupt that lets the I2S
 * interrupt in at once (ISR_NOBLOCK). */

void time_init(void);
uint16_t millis(void);
uint16_t millis_since(uint16_t since);

#endif

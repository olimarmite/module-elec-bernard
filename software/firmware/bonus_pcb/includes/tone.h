#ifndef TONE_H
#define TONE_H

#include <stdint.h>

void tone_init(uint16_t freq_hz);
int16_t tone_next(void);

#endif

#ifndef HEAT_H
#define HEAT_H

#include <avr/io.h>
#include <util/delay.h>
#include "behaviour.h"


#define COLD_LIMIT 125
#define HOT_LIMIT 115

emotion_func_t get_cold();
emotion_func_t get_hot();
void check_heat();

#endif

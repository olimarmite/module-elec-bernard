#ifndef HEAT_H
#define HEAT_H

#include <avr/io.h>
#include <util/delay.h>
#include "behaviour.h"


#define COLD 100
#define HOT 150

emotion_func_t get_cold();
emotion_func_t get_hot();
void check_heat();

#endif

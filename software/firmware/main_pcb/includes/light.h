#ifndef LIGHT_H
#define LIGHT_H

#include <avr/io.h>
#include <util/delay.h>
#include "behaviour.h"

void check_brightness();

#define SHADOW 100
#define BRIGTH 150

void check_brightness();

emotion_func_t get_bright();
emotion_func_t get_shadow();

#endif

#ifndef VOLUME_H
# define VOLUME_H

#include <avr/io.h>
#include "uart.h"
#include <util/delay.h>

void adc_init();
void volume_change();
void change_volume(uint16_t volume);


#endif
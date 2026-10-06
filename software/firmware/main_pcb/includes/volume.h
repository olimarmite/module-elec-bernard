#ifndef VOLUME_H
# define VOLUME_H

#include <avr/io.h>

void volume_update();
uint8_t volume_get();
uint8_t has_volume_changed();

#endif

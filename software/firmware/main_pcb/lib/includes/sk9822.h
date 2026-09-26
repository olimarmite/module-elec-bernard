#ifndef  SK9822_H
# define SK9822_H

# include <avr/io.h>
# include "shader.h"

# define SPIM_LED_STRIP_BAUDS 1152000
# define LED_COUNT 60

void SK9822_init();
void SK9822_update_led_strip();

void SK9822_update_led_strip_shader(led_rgba_pixel_shader pixelShader, void *context);


#endif
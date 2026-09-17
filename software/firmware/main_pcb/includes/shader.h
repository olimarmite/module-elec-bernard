#ifndef SHADER_H
# define SHADER_H

# include <avr/io.h>

#include "color.h"

typedef t_color led_rgba_pixel_shader(uint8_t ledId, void *context) ;

t_color led_strip_shader_red(
    uint8_t ledId __attribute__((unused)),
    void *context __attribute__((unused))
);

#endif
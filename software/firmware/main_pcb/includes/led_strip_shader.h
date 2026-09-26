#ifndef LED_STRIP_SHADER_H
# define LED_STRIP_SHADER_H

# include "shader.h"

t_color led_strip_shader_red(
    uint8_t ledId __attribute__((unused)),
    void *context __attribute__((unused))
);

#endif

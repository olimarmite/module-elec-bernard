# include "shader.h"
# include "color.h"

t_color led_strip_shader_red(
    uint8_t ledId __attribute__((unused)),
    void *context __attribute__((unused))
){
    
    return (t_color) {255 , 255 * (ledId % 2), 0 , 255 * ((ledId + 1) % 2)};
}

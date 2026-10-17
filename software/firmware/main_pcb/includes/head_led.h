#ifndef HEAD_LED_H
# define HEAD_LED_H

#include "color.h"

void head_led_init();
void head_led_update();
void head_led_set_main_color(t_color color);
void head_led_set_cheek_color(t_color color);
void head_led_set_secondary_color(t_color color);


#endif
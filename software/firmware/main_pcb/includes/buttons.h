#ifndef BUTTONS_H
# define BUTTONS_H
#include <avr/io.h>
#include "uart.h"



typedef enum {
    BUTTON_ID_PREV,
    BUTTON_ID_NEXT,
    BUTTON_ID_PAUSE,
    BUTTON_ID_HEAD,
} button_id_t;

void buttons_init();
uint8_t button_pressed();

uint8_t buttons_update();
uint8_t is_button_short_pressed(button_id_t buttonId);
uint8_t is_button_long_pressed(button_id_t buttonId);
uint8_t is_button_is_down(button_id_t buttonId);
uint8_t is_button_is_down_once(button_id_t buttonId);



#endif
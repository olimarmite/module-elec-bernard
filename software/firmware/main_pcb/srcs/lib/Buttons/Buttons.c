#include "Buttons.h"

//set next, prev and pause on input and activate pull up on them
void buttons_init(){
    DDRE |= (0 << DDE7) | (0 << DDE6) | (0 << DDE5);
    PORTE |= (1 << PE7) | (0 << PE6) | (0 << PE5);
}


//check if one of the tree (prev, next,pause) is pushed
//return a 8byte with the 3 last avec respectively prev, next and pause
//(button_pressed << 1 == )
uint8_t buttons_pressed(){
    uint8_t button_pressed = 0;
    if (!(PINE & (1 << PE5)))//prev pressed
        button_pressed |= 1 << 1;
    if (!(PINE & (1 << PE6)))//next pressed
        button_pressed |= 1 << 2;
    if (!(PINE & (1 << PE7)))// pause pressed
        button_pressed |= 1 << 3;

    return button_pressed;
}

void buttons_triger(uint8_t buttons){
    if (!(buttons & (1 << PREV_BTN)))
        uart_printstr("prev pressed\r\n");
    if (!(buttons & (1 << NEXT_BTN)))
        uart_printstr("next pressed\r\n");
    if (!(buttons & (1 << PAUSE_BTN)))
        uart_printstr("pause pressed\r\n");
}
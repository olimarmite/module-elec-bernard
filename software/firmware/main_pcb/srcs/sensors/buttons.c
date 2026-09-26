#include "buttons.h"

//set next, prev and pause on input and activate pull up on them
void buttons_init(){
    DDRE |= (0 << DDE7) | (0 << DDE6) | (0 << DDE5);
    PORTE |= (1 << PE7) | (0 << PE6) | (0 << PE5);
}

void prev(){
    uart_printstr("prev pressed\r\n");

}

void next(){
    uart_printstr("next pressed\r\n");

}

void pause(){
    uart_printstr("pause pressed\r\n");

}


//check if one of the tree (prev, next,pause) is pushed and call associated fnct
// must put a delay on press !!!
uint8_t button_pressed(){
    uint8_t button_pressed = 0;
    if (!(PINE & (1 << PE5)))//prev pressed
        prev();
    else if (!(PINE & (1 << PE6)))//next pressed
        next();
    else if (!(PINE & (1 << PE7)))// pause pressed
        pause();
    return button_pressed;
}

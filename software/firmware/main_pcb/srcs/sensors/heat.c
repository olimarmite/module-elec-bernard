#include "heat.h"
#include "eyes_animations.h"
#include "expressions.h"
#include "uart.h"
#include <stdint.h>

uint8_t heat;



emotion_func_t get_cold(){
    if (heat < COLD_LIMIT)
        return react_cold;
    return 0;
}

emotion_func_t get_hot(){
    if(heat > HOT_LIMIT)
        return react_hot;
    return 0;

}

void check_heat(){
    //select ADC0 (heat)
    ADMUX &= ~((1 << MUX0) | (1 << MUX1) | (1 << MUX2) | (1 << MUX3) | (1 << MUX4));
    ADCSRB &= ~((1 << MUX5));

    _delay_us(10); // TODO: Use global state instead
    //start reading
    ADCSRA |= (1 << ADSC);
    while(ADCSRA & (1 << ADSC));
    heat = ADCH;

    // uart_printstr("heat value is :");
    // uart_print_nbr(heat);
    // uart_printstr("\r\n");
}

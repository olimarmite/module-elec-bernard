#include "light.h"
#include <stdint.h>
#include "expressions.h"
#include "uart.h"

uint8_t light;

emotion_func_t get_bright(){
    if (light < BRIGTH_LIMIT)
        return react_bright;
    return 0;
}

emotion_func_t get_shadow(){
    if(light > SHADOW_LIMIT)
        return react_dark;
    return 0;
}

void check_brightness(){
    //select ADC0 (heat)
    ADMUX &= ~((1 << MUX1) | (1 << MUX2) | (1 << MUX3) | (1 << MUX4));
    ADMUX |= (1 << MUX0);
    ADCSRB &= ~((1 << MUX5));

    _delay_us(10); // TODO: Use global state instead
    //start reading
    ADCSRA |= (1 << ADSC);
    while(ADCSRA & (1 << ADSC));
    light = ADCH;

    // uart_printstr("ADC light ret :");
    // uart_print_nbr(light);
    // uart_printstr("\r\n");
}

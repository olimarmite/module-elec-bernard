#include "heat.h"

void change_expression(){

}

void checkheat(){
    uint8_t adcRet = 0;
    static uint8_t normalHeat = 150;

    //select ADC0 (heat)
    ADMUX &= ~((1 << MUX0) | (1 << MUX1) | (1 << MUX2) | (1 << MUX3) | (1 << MUX4));
    ADCSRB &= ~((1 << MUX5));

    _delay_us(10); // TODO: Use global state instead
    //start reading
    ADCSRA |= (1 << ADSC);
    while(ADCSRA & (1 << ADSC));
    adcRet = ADCH;

    if(adcRet < normalHeat)
        change_expression();
    else if(adcRet > normalHeat)
        change_expression();
    else
        change_expression();
}

#include "adc.h"

void adc_init(){

    DDRF &= ~(1 << DDF0);//set heat in input

    //ADC enable
    ADCSRA |= (1 << ADEN);

    //prescaler choice
    ADCSRA |= (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0);

    //choosing AVCC ith external capa on AREF
    ADMUX &= ~(1 << REFS1);
    ADMUX |= (1 << REFS0);

    //choosing 8bit result
    ADMUX |= (1 << ADLAR);

    //manual read
    ADCSRA &= ~(1 << ADATE);

    //lecture "vide" pour stabiiliser ADC
    ADCSRA |= (1 << ADSC);
}

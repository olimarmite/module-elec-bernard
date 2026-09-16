#include "adc.h"

//ADMUX &= ~(...) to set bit to 0

void volume_change(){
    //choosing volume ADC (ADC2)
    ADMUX &= ~((1 << MUX4) | (1 << MUX3) | (1 << MUX2) | (1 << MUX0));
    ADCSRB &= ((1 << MUX5));
    ADMUX |= (1 << MUX1);


}


void adc_init(){
    //choosing AVCC ith external capa on AREF
    ADMUX &= ~((1 << REFS1));
    ADMUX |= (1 << REFS0);

    //choosing 8bit result
    ADMUX |= (1 << ADLAR);

    //ADC enable
    ADCSRA |= (1 << ADEN);
    ADCSRA &= (1 << ADATE);
}
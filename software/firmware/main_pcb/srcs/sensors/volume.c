#include <util/delay.h>

#include "volume.h"
#include "uart.h"

//ADMUX &= ~(...) to set bit to 0

void change_volume(uint16_t volume){
    uart_printstr("volume is ");
    uart_print_nbr(volume);
    uart_printstr("%.\r\n");
}

void volume_change(){
    //choosing ADC2 (volume)
    uint8_t adcRet = 0;
    uint16_t volume = 0;
    ADMUX &= ~((1 << MUX4) | (1 << MUX3) | (1 << MUX2) | (1 << MUX0));
    ADCSRB &= ~((1 << MUX5));
    ADMUX |= (1 << MUX1);

    _delay_us(10);
    //start reading
    ADCSRA |= (1 << ADSC);
    while(ADCSRA & (1 << ADSC))
        ;
    adcRet = ADCH;

    //for debug
    /*
    uart_printstr("before calcul, adcRet is :")
    uart_print_nbr(adcRet);
    uart_printstr(".\r\n");
    */
    volume = adcRet * 100 / 255;//get pourcentage
    change_volume(volume);
}

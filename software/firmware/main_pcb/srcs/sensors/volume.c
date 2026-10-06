#include <util/delay.h>

#include "volume.h"

typedef struct {
    uint8_t volume;
    uint8_t volumeChanged;
} volume_state_t;

volume_state_t volumeState;

//ADMUX &= ~(...) to set bit to 0

void change_volume(uint8_t volume){
    uint8_t dist = (volumeState.volume > volume) ? volumeState.volume - volume : volume - volumeState.volume;

    if (dist > 1)
    {
        volumeState.volume = volume;
        volumeState.volumeChanged = 1;
    }
}

void volume_update(){
    volumeState.volumeChanged = 0;
    //choosing ADC2 (volume)
    uint8_t adcRet = 0;
    ADMUX &= ~((1 << MUX4) | (1 << MUX3) | (1 << MUX2) | (1 << MUX0));
    ADCSRB &= ~((1 << MUX5));
    ADMUX |= (1 << MUX1);

    _delay_us(10); // TODO: Use global state instead
    //start reading
    ADCSRA |= (1 << ADSC);
    while(ADCSRA & (1 << ADSC));
    adcRet = ADCH;

    //for debug
    /*
    uart_printstr("before calcul, adcRet is :")
    uart_print_nbr(adcRet);
    uart_printstr(".\r\n");
    */
    // volume = adcRet;//adcRet * 100 / 255;//get pourcentage
    change_volume(adcRet);
}


uint8_t has_volume_changed()
{
    return volumeState.volumeChanged;
}

uint8_t volume_get()
{
    return  volumeState.volume;
}
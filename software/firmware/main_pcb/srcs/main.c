#include "uart.h"
#include "max7219.h"
#include "spi.h"
#include "buttons.h"
#include "adc.h"
// #include <util/delay.h>
# include "eyes.h"

void debug_led_init(){
    DDRJ |= (1 << DDJ6);
    PORTJ |= (0 << PJ6);
}


void init()
{
    adc_init();
    uart_init(MYUBRR);
    buttons_init();
    debug_led_init();
    SPI_master_init();
    MAX7219_init();     
}





int main() {
    init();

    uart_printstr("Started !\n\r");
    
    while (1)
    {
        eyes_animate();
        button_pressed();
        volume_change();
    }
}





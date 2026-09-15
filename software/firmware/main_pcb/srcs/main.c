#include "uart.h"
#include "max7219.h"
#include "spi.h"
#include "Buttons.h"
// #include <util/delay.h>
# include "eyes.h"

void init()
{

    uart_init(MYUBRR);
    buttons_init();
    debug_led_init();
    SPI_master_init();
    MAX7219_init();     
}



void debug_led_init(){
    DDRJ |= (1 << DDJ6);
    PORTJ |= (0 << PJ6);
}


int main() {
    init();

    uart_printstr("Started !\n\r");
    
    while (1)
    {
      eyes_animate();
    }

}





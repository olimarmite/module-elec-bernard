#include "uart.h"
#include "max7219.h"
#include "spi.h"
#include "buttons.h"
#include "adc.h"
#include "volume.h"
#include "led_strip_shader.h"
// #include <util/delay.h>
# include "eyes.h"
#include <avr/sfr_defs.h>
#include "sk9822.h"

# include "api_uart.h"
#include "time.h"
#include "deltatime.h"
#include "expressions.h"

void debug_led_init(){
    DDRJ |= (1 << DDJ6);
    PORTJ &= (0 << PJ6);
}


void init()
{
    adc_init();
    uart_init(MYUBRR);
    buttons_init();
    debug_led_init();
    SPI_master_init();
    MAX7219_init();
    SK9822_init();     
    test_timers();
}

int main() {
    init();

    uart_printstr("Started !\n\r");
    
    eyes_init();
    expressions_init();
    
    while (1)
    {
        deltaTime_tick();

        api_uart_tick();

        SK9822_update_led_strip_shader(led_strip_shader_red, 0);
    
        expressions_update();
        

        // button_pressed();
        // volume_change();
    }
}





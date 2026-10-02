#include "uart.h"
#include "max7219.h"
#include "spi.h"
#include "buttons.h"
#include "adc.h"
#include "volume.h"
#include "led_strip_shader.h"
#include "screen.h"
#include "ssd1322.h"
#include <util/delay.h>
# include "eyes.h"
#include <avr/sfr_defs.h>
#include "sk9822.h"

# include "api_uart.h"
#include "time.h"
#include "deltatime.h"
#include "expressions.h"

#include "head_led.h"

void debug_led_init(){
    DDRJ |= (1 << DDJ6);
    PORTJ &= (0 << PJ6);
}
// 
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
    screen_init();
    ssd1322_init();
    MAX7219_init();     
}

int main() {
    init();

    uart_printstr("Started !\n\r");
    
    eyes_init();
    head_led_init();
    expressions_init();
    
    screen_print_char(':', 30 , Line1);
    screen_print_char(')', 32 , Line1);
    screen_putstr("Hello world", 30, Line2);
    screen_putstr("OLIMARTI + SHAKSHAK = <3", 30, Line3);
    screen_putstr("OOLIVIER", 30, Line3);



    while (1)
    {
        deltaTime_tick();

        api_uart_tick();
        
        
        expressions_update();
        

        // button_pressed();
        // volume_change();
        // eyes_animate();
        // actualise_screen();
    }
}

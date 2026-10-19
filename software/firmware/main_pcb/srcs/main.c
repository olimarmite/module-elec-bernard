#include "mmwave.h"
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
#include "heat.h"
#include "light.h"
#include "behaviour.h"

# include "api_uart.h"
#include "time.h"
#include "deltatime.h"
#include "expressions.h"

#include "head_led.h"
#include "media.h"
#include "bonus_api.h"

void debug_led_init(){
    DDRJ |= (1 << DDJ6);
    PORTJ &= ~(1 << PJ6);
}

void level_shifter_init()
{
    DDRH |= (1 << DDH6);
    PORTH |= (1 << PH6);
}

void init()
{
    level_shifter_init();
    _delay_ms(100);
    adc_init();
    uart_init(MYUBRR);
    bonus_api_init();
    buttons_init();
    debug_led_init();
    SPI_master_init();
    
    SK9822_init();
    test_timers();
    screen_init();
    ssd1322_init();

    MAX7219_init();
    behaviourState.happyness = 100;
}

int main() {
    init();

    uart_printstr("Started !\n\r");
    
    eyes_init();
    head_led_init();
    expressions_init();
    
    screen_putstr("xx:xx", 30, Line3);
    screen_putstr("|__________________|", XOffsetDurationBar, Line3);
    screen_putstr("xx:xx", 80, Line3);
    screen_putstr("Hello World", 30, Line2);
    screen_putstr("pkorsako + olimarti = Bernard", 30, Line1);

    mmwave_init();
    
    // static uint16_t uwu;

    while (1)
    {
        deltaTime_tick();
        // uart_print_nbr(deltaTime_get());
        buttons_update();
        volume_update();
        api_uart_tick();
        bonus_api_tick();
        check_heat();
        check_brightness();
        // expressions_update();
        media_update();
        actualise_screen();

        mmwave_update();


        // if (millis_since(uwu) > 10000)
        // {
            //     uwu = millis();
        //     // screen_putstr("                         ", 30, Line2);
        // }
        // screen_putstr(media_get_state()->title, 30, Line2);
    

        if (is_button_short_pressed(BUTTON_ID_PAUSE))
        {
            // uart_printstr("Short press on Pause\r\n");
            reactive_emotion(EVENT_BUTTON_PAUSE);
            media_pause();
        }

        if (is_button_long_pressed(BUTTON_ID_PAUSE))
        {
            media_toggle_source();
        }

        if (is_button_short_pressed(BUTTON_ID_NEXT))
        {
            // uart_printstr("Short press on Pause\r\n");
            reactive_emotion(EVENT_BUTTON_NEXT);
            media_next();
        }

        if (is_button_short_pressed(BUTTON_ID_PREV))
        {
            // uart_printstr("Short press on Pause\r\n");
            reactive_emotion(EVENT_BUTTON_PREV);
            media_previous();
        }

        if (is_button_is_down_once(BUTTON_ID_HEAD))
        {
            reactive_emotion(EVENT_BUTTON_HEAD);
            uart_printstr("TAP\r\n");
            
        }

        if (mmwave_human_entered())
            reactive_emotion(EVENT_HUMAN_ENTERED);

        if (mmwave_is_target_moving())
            look_at(mmwave_get_fastest_target());

        if (has_volume_changed())
        {
            media_change_volume(volume_get());
        }
        behaviour_update();
        eyes_update();
        head_led_update();
        update_head_cheeks();
    }
}

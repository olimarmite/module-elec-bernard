#include "usart_spim.h"
#include "sk9822.h"
#include "shader.h"

void SK9822_send_start_frame()
{
 // send 32 bit with value of 0
 usart3_spim_tx(0x0); //8
 usart3_spim_tx(0x0); //16
 usart3_spim_tx(0x0); //24
 usart3_spim_tx(0x0); //32
}


void SK9822_send_led_frame(uint8_t intensity ,uint8_t blue, uint8_t green, uint8_t red)
{
 usart3_spim_tx(intensity | 0b11100000); // Each frame start with 3 ones
 usart3_spim_tx(blue);
 usart3_spim_tx(green);
 usart3_spim_tx(red);
}


void SK9822_send_stop_frame()
{
 // send 32 bit with value of 1
 usart3_spim_tx(0xFF); //8
 usart3_spim_tx(0xFF); //16
 usart3_spim_tx(0xFF); //24
 usart3_spim_tx(0xFF); //32
}


typedef struct {
    uint8_t lastLedUpdated;
    uint8_t tansmitionStarted;
    uint8_t frame[4];
} sk9822_state_t;


sk9822_state_t sk9822State = {0, 0, {0, 0, 0, 0}};

void SK9822_init()
{
    usart3_init_spim(SPIM_LED_STRIP_BAUDS);
}

// static void _SK9822_update_led_strip_example()
// {
//     SK9822_send_start_frame();
//     for (int i = 0; i < 60; ++i) {
//         SK9822_send_led_frame(0xFF,0xFF,0x01,0xFF);
//     }
//     SK9822_send_stop_frame();
// }

void SK9822_update_led_strip_shader(led_rgba_pixel_shader pixelShader, void *context)
{
    if (!usart3_is_transmit_buffer_empty())
    {
        return;
    }
    if (sk9822State.tansmitionStarted == 0)
    {
        SK9822_send_start_frame();
        sk9822State.tansmitionStarted = 1;
        return;
    }
    if (sk9822State.lastLedUpdated < LED_COUNT)
    {        
        t_color value = pixelShader(sk9822State.lastLedUpdated, context);
        SK9822_send_led_frame(value.a,value.b,value.g,value.r);
        ++ sk9822State.lastLedUpdated;
        return;
    }
    else {
        SK9822_send_stop_frame();
        sk9822State.tansmitionStarted = 0;
        sk9822State.lastLedUpdated = 0;
    }
}



// void SK9822_update_led_strip_shader(led_rgba_pixel_shader pixelShader, void *context)
// {
//     SK9822_send_start_frame();
//     for (int i = 0; i < 60; ++i) {
//         t_color value = pixelShader(i, context);
//         SK9822_send_led_frame(value.a,value.b,value.g,value.r);
//     }
//     SK9822_send_stop_frame();
// }
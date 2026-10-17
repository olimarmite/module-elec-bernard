#include "led_strip_shader.h"
#include "sk9822.h"
#include "time.h"


// Inspired from FastLed Lib
uint8_t triwave8(uint8_t input)
{
    if (input & 128)
    {
        input = 255 - input;
    }
    return input << 1;
}

// Inspired from FastLed Lib
uint8_t ease8_in_out_cubic(uint8_t input)
{
    //3x² − 2x³
    uint8_t ii = ((uint16_t)input * input) >> 8;
    uint8_t iii = ((uint16_t) ii * input) >> 8;
    
    uint16_t r = ((uint16_t) ii * 3) - ((uint16_t) iii* 2);
    if (r & 0x100)
    {
        return 255;
    }
    return r;
}

// Inspired from FastLed Lib
uint8_t cubicwave8(uint8_t input)
{
    return ease8_in_out_cubic(triwave8(input));
}

// Inspired from FastLed Lib
uint8_t lerp8(uint8_t a, uint8_t b, uint8_t frac)
{
    if (a < b)
    {
        return a + (((uint16_t)(b - a) * (frac + 1)) >> 8); // Divise par 256
    }
    else {
        return a - (((uint16_t)(a - b) * (frac + 1)) >> 8);
    }
}

//On pourrait faire des meilleures interpolation avec HSL ou LCH 
t_color color_lerp(t_color color1, t_color color2, uint8_t frac)
{
    t_color result;
    result.r = lerp8(color1.r, color2.r, frac);
    result.g = lerp8(color1.g, color2.g, frac);
    result.b = lerp8(color1.b, color2.b, frac);
    result.a = lerp8(color1.a, color2.a, frac);

    return result;
}


typedef t_color led_rgba_pixel_shader_filter(uint8_t ledId, t_color inputColor);


typedef struct
{
    uint16_t frameTime;
    t_color mainColor;
    t_color secondaryColor;
    t_color cheekColor;
} head_state_t;

static head_state_t headState;

t_color filter_damier(
    uint8_t ledId,
    t_color inputColor
){

    inputColor.a = inputColor.a * ((ledId) % 2);
    return inputColor;
}

t_color filter_breath(
    uint8_t ledId,
    t_color inputColor
){
    inputColor.a = cubicwave8(headState.frameTime >> 4);
    return inputColor;
}

t_color filter_wave(uint8_t ledId, t_color inputColor)
{
    uint8_t time = headState.frameTime >> 3;
    inputColor.a = cubicwave8(ledId * 8 + time);
    return inputColor;
}

t_color generator_gradient_wave(uint8_t ledId, t_color inputColor, t_color secondaryColor, uint8_t width, uint8_t speed)
{
    uint8_t time = headState.frameTime >> 4;
    return color_lerp(inputColor, secondaryColor,cubicwave8(ledId * width + time * speed));
}

t_color generator_solid_color()
{
    return headState.mainColor;
}

t_color compute_head_pixel_color(uint8_t ledId){
    t_color inputColor;
    
    inputColor = generator_solid_color();

    inputColor = generator_gradient_wave(ledId, inputColor, (t_color){255, 0, 10, 255}, 22, 2);
    inputColor = generator_gradient_wave(ledId, inputColor, (t_color){255, 0, 0, 10}, 160, 1);
    inputColor = generator_gradient_wave(ledId, inputColor, (t_color){255, 0, 5, 100}, 38, 2);
    

    return  inputColor;
}

t_color compute_cheek_pixel_color(
    uint8_t ledId __attribute__((unused))
){
    
    return headState.cheekColor;
}

t_color compute_pixel_color(uint8_t ledId){
    if (ledId == 0)
    {
        headState.frameTime = millis();
    }
    if (ledId < 2) // TODO Check
    {
        return compute_cheek_pixel_color(ledId);
    }    
        return compute_head_pixel_color(ledId);
}


void head_led_init()
{
    headState.mainColor = (t_color){ 255,255,255,255};
    headState.cheekColor = (t_color){ 0,0,0,0 };
    SK9822_update_led_strip_shader(compute_pixel_color);
}


void head_led_update()
{
    SK9822_update_led_strip_shader(compute_pixel_color);
}

void head_led_set_main_color(t_color color)
{
    headState.mainColor = color;
}

void head_led_set_secondary_color(t_color color)
{
    headState.secondaryColor = color;
}

void head_led_set_cheek_color(t_color color)
{
    headState.cheekColor = color;
}
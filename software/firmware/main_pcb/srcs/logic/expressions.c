
#include "eyes_animations.h"
#include "eyes.h"
#include "time.h"

typedef enum 
{
    EXPRESSION_IDLE,
    EXPRESSION_HAPPY,
} expression_animation_t;

void expression_happy()
{
    eyes_animation_play(&eyeAnimationMap[EYES_ANIMATION_HAPPY], ANIMATION_MODE_LOOP);
}

// struct
// {
//     head_animation;
//     eyes_animation;
//     cheek_animation;
//     antena_animation;  
// };


void expressions_init()
{
    eyes_animation_start();
}

void expressions_update()
{
    static uint8_t test = 1;
    if (millis() > 10000 && test)
    {
        expression_happy();
        test = 0;
    }
    eyes_update();
}
#include "buttons.h"
#include "eyes.h"
#include "time.h"
#include "head_led.h"
#include "eyes_animations.h"
#include "behaviour.h"


// Color palette (RGBA)
# define COLOR_ORANGE (t_color){255,80,10,255}
# define COLOR_WHITE (t_color){255,255,255,255}
# define COLOR_RED (t_color){255,0,0,255}
# define COLOR_DARK_RED (t_color){200,0,0,255}
# define COLOR_BLUE (t_color){0,0,255,150}
# define COLOR_PINK (t_color){255,51,255,150}
# define COLOR_MORE_PINK (t_color){255,51,153,255}
# define COLOR_BLACK (t_color){0,0,0,0}
# define COLOR_YELLOW (t_color){255,255,0,255}
# define COLOR_TURQUOISE (t_color){51,255,255,255}
# define COLOR_BLUE_ICE (t_color){102,178,255,255}
# define COLOR_SAND (t_color){255,153,51,150}
# define COLOR_PALE_RED (t_color){255,200,200,150}
# define COLOR_DARK_BLUE (t_color){0,0,60,250}
# define COLOR_GREEN (t_color){0,204,0,255}
# define COLOR_BROWN (t_color){102,51,0,255}
// # define COLOR_

t_color layer1_led_main_color;
t_color layer1_led_secondary_color;
t_color layer1_cheeks_colore;

// static struct behaviour_state
// {
//     uint8_t headTapCount;
//     uint16_t lastHeadTapTime;
//     uint16_t secondTimerLastTick;
// } behaviourState;


static void eyes_animation_play_by_id(
    eyes_animations_id_t animationId,
    animation_mode_t animationMode,
    uint8_t layer
)
{
    eyes_animation_play(&eyeAnimationMap[animationId], animationMode, layer);

}

//play animation loop
void eye_play_mood(eyes_animations_id_t animationId)
{
    eyes_animation_play_by_id(animationId, ANIMATION_MODE_LOOP, 0);
}

//play animation once
void eye_play_react(eyes_animations_id_t animationId)
{
    eyes_animation_play_by_id(animationId, ANIMATION_MODE_SINGLE, 1);
}

void set_head_cheek_layer1(t_color main_color, t_color secondary_color, t_color cheeks_color)
{
        layer1_led_main_color = main_color;
        layer1_led_secondary_color = secondary_color;
        layer1_cheeks_colore = cheeks_color;
}

//stop current react, back to mood
void eye_stop_react()
{
    eyes_animation_stop(1);
}

void react_cold()
{
    
    head_led_set_cheek_color(COLOR_BLUE_ICE);
    head_led_set_main_color(COLOR_WHITE);
    head_led_set_secondary_color(COLOR_BLUE_ICE);
    eye_play_react(EYES_ANIMATION_REACT_COLD);
}

void react_hot()
{
    eye_play_react(EYES_ANIMATION_REACT_HEAT);
    head_led_set_main_color(COLOR_RED);
    head_led_set_secondary_color(COLOR_DARK_RED);
    head_led_set_cheek_color(COLOR_RED);
}

void react_bright()
{
    eye_play_react(EYES_ANIMATION_REACT_SUNGLASSES);
    head_led_set_main_color(COLOR_TURQUOISE);
    head_led_set_secondary_color(COLOR_YELLOW);
}

void react_dark()
{
    eye_play_react(EYES_ANIMATION_REACT_SLEEPY);
    head_led_set_main_color(COLOR_SAND);
    head_led_set_secondary_color(COLOR_BLACK);
}

void react_prev()
{
    eye_play_react(EYES_ANIMATION_REACT_PREV);
}

void react_next()
{
    eye_play_react(EYES_ANIMATION_REACT_NEXT);
}

void react_look_left()
{
    eye_play_react(EYES_ANIMATION_REACT_LOOK_LEFT);
}

void react_look_right()
{
    eye_play_react(EYES_ANIMATION_REACT_LOOK_RIGHT);
}

void react_look_straight()
{
    eye_stop_react();
}

void react_too_close()
{
    eye_play_react(EYES_ANIMATION_REACT_TOO_CLOSE);
    head_led_set_cheek_color(COLOR_PALE_RED);
}

void react_lonely()
{
    eye_play_react(EYES_ANIMATION_MOOD_LONELY);
}

void react_pat_pat()
{
    eye_play_react(EYES_ANIMATION_REACT_HEART);
    head_led_set_main_color(COLOR_PINK);
    head_led_set_secondary_color(COLOR_MORE_PINK);
    head_led_set_cheek_color(COLOR_MORE_PINK);
    change_happyness(50);
}

void mood_cry_start()
{
    eye_play_mood(EYES_ANIMATION_MOOD_CRY);//is very sad;
    head_led_set_main_color(COLOR_DARK_BLUE);
    head_led_set_secondary_color(COLOR_BLACK);
    set_head_cheek_layer1(COLOR_DARK_BLUE, COLOR_BLACK, COLOR_DARK_BLUE);
}

void mood_sad_start()
{
    eye_play_mood(EYES_ANIMATION_MOOD_SAD);
    head_led_set_main_color(COLOR_BLUE);
    head_led_set_secondary_color(COLOR_DARK_BLUE);
    set_head_cheek_layer1(COLOR_BLUE, COLOR_DARK_BLUE, COLOR_BLACK);
}

void mood_idle_start()
{
    eye_play_mood(EYES_ANIMATION_MOOD_IDLE);
    head_led_set_main_color(COLOR_RED);
    head_led_set_secondary_color(COLOR_BLUE);
    set_head_cheek_layer1(COLOR_RED, COLOR_BLUE, COLOR_BLACK);
}

void mood_happy_start()
{   
    eye_play_mood(EYES_ANIMATION_MOOD_HAPPY);
    head_led_set_main_color(COLOR_GREEN);
    head_led_set_secondary_color(COLOR_RED);
    set_head_cheek_layer1(COLOR_GREEN, COLOR_RED, COLOR_BLACK);
}

void mood_idle_sparkle()

{
    eye_play_mood(EYES_ANIMATION_REACT_SMILE_SPARKLE);//VERRY HAPPY
    head_led_set_main_color(COLOR_PINK);
    head_led_set_secondary_color(COLOR_TURQUOISE);
    set_head_cheek_layer1(COLOR_PINK, COLOR_TURQUOISE, COLOR_PINK);
    head_led_set_cheek_color(COLOR_PINK);
}

void mood_grumpy_start()
{   
    eye_play_mood(EYES_ANIMATION_MOOD_BORED);
    head_led_set_main_color(COLOR_DARK_RED);

}

void react_smile()
{
    eye_play_react(EYES_ANIMATION_REACT_SMILE);

}

void react_heart()
{
    eye_play_react(EYES_ANIMATION_REACT_HEART);
}

void react_annoyed()
{
    eye_play_react(EYES_ANIMATION_REACT_ANNOYED);
}

void expressions_blush()
{
    head_led_set_cheek_color(COLOR_RED);
}

void expressions_blush_reset()
{
    head_led_set_cheek_color(COLOR_BLACK);
}

void expressions_init()
{
    change_happyness(100);
    mood_idle_start();
}

void update_head_cheeks()
{
    if (is_animation_finished(1))
    {
        // uart_printstr("POUTIIUIUIUIUOIA\r\n");
        head_led_set_main_color(layer1_led_main_color);
        head_led_set_secondary_color(layer1_led_secondary_color);
        head_led_set_cheek_color(layer1_cheeks_colore);
    }
}

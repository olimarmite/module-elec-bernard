#include "buttons.h"
#include "eyes.h"
#include "time.h"
#include "head_led.h"
#include "eyes_animations.h"
#include "behaviour.h"


// Color palette
# define COLOR_ORANGE (t_color){255,80,10,255}
# define COLOR_WHITE (t_color){255,255,255,255}
# define COLOR_RED (t_color){255,0,0,255}
# define COLOR_DARK_RED (t_color){100,0,0,255}
# define COLOR_BLUE (t_color){0,0,255,255}
# define COLOR_PINK (t_color){255,51,255,150}
# define COLOR_BLACK (t_color){0,0,0,0}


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

//stop current react, back to mood
void eye_stop_react()
{
    eyes_animation_stop(1);
}

void react_cold()
{
    head_led_set_cheek_color(COLOR_BLUE);
    head_led_set_main_color(COLOR_WHITE);
    head_led_set_secondary_color(COLOR_BLUE);
    eye_play_react(EYES_ANIMATION_REACT_COLD);
}

void react_hot()
{
    eye_play_react(EYES_ANIMATION_REACT_HEAT);
    head_led_set_main_color(COLOR_RED);
}

void react_bright()
{

}

void react_dark()
{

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
}

void react_lonely()
{
    eye_play_react(EYES_ANIMATION_MOOD_LONELY);
}

void react_pat_pat()
{
    eye_play_react(EYES_ANIMATION_REACT_HEART);
    head_led_set_main_color(COLOR_PINK);
    change_happyness(50);
}

void mood_happy_start()
{   
    eye_play_mood(EYES_ANIMATION_MOOD_HAPPY);
    head_led_set_main_color(COLOR_ORANGE);
}

void mood_sad_start()
{   
    eye_play_mood(EYES_ANIMATION_MOOD_SAD);
    head_led_set_main_color(COLOR_BLUE);
}

void mood_grumpy_start()
{   
    eye_play_mood(EYES_ANIMATION_MOOD_BORED);
    head_led_set_main_color(COLOR_DARK_RED);

}

void mood_cry_start()
{
    eye_play_mood(EYES_ANIMATION_MOOD_CRY);//is very sad;
    head_led_set_main_color(COLOR_BLUE);
}

void mood_idle_start()
{
    eye_play_mood(EYES_ANIMATION_MOOD_IDLE);
    head_led_set_main_color(COLOR_WHITE);
}

void mood_idle_sparkle()
{
    eye_play_mood(EYES_ANIMATION_REACT_SMILE_SPARKLE);//VERRY HAPPY
    head_led_set_cheek_color(COLOR_PINK);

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

// // Should probably move to Behaviour.c 
// static void behaviour_logic()
// {
//     // Tap sur la tete proto

//     if (is_button_short_pressed(BUTTON_ID_HEAD))
//     {
//         // Head TAP -> Happy
//         if (behaviourState.headTapCount < 255)
//         {
//             behaviourState.headTapCount += 1;
//         }
//         behaviourState.lastHeadTapTime = millis();
//         if (behaviourState.headTapCount < 3)
//         {
//             react_heart();
//             // Gros impact
//         }
//         else if (behaviourState.headTapCount < 5)
//         {
//             react_smile();
//             // Commence a s'habituer mais happy
//         }
//         else if (behaviourState.headTapCount < 10)
//         {
//             react_annoyed();
//             // Plus d'impact
//         }
//         else if (behaviourState.headTapCount == 10)
//         {
//             mood_grumpy_start(); // Plutot faire un systeme d'humeur ? ex HappynessLevel 0 -> 255 ?
//             // Pas content
//         }
//         else
//         {
//             react_annoyed();
//         }
//     }

//     uint8_t secondTick = 0;
//     if (millis_since(behaviourState.secondTimerLastTick) >= 1000)
//     {
//         behaviourState.secondTimerLastTick = millis();
//         secondTick = 1;
//     }
    
//     if (secondTick && behaviourState.headTapCount > 0 && millis_since(behaviourState.lastHeadTapTime) > 5000)
//     {
//         behaviourState.headTapCount -= 1;
//         // grumpy
//         if (behaviourState.headTapCount == 9)
//         {
//             mood_idle_start();
//         }
//     }

//     // MMwave test :
// }


void expressions_init()
{
    eye_play_mood(EYES_ANIMATION_MOOD_CRY);
    eye_play_react(EYES_ANIMATION_REACT_HEART);
}

// void expressions_update()
// {
//     // static uint8_t test = 1;

//     // if (millis() > 10000 && test)
//     // {
//     //     expression_happy();
//     //     test = 0;
//     // }

//     behaviour_logic();
//     // behaviour_update();
//     eyes_update();
//     head_led_update();
// }
#include <stdint.h>

#include "behaviour.h"
#include "time.h"
#include "buttons.h"
#include "eyes_animations.h"
#include "heat.h"
#include "light.h"
#include "expressions.h"
#include "head_led.h"


#include <stdint.h>

static emotion_func_t emotionTab[SHORT_EMOTION_TAB_SIZE];
static uint16_t rng_state = 12345;

uint16_t xorshift16(void)
{
    uint16_t x = rng_state;

    x ^= x << 7;
    x ^= x >> 9;
    x ^= x << 8;

    rng_state = x;
    return x;
}

void change_happyness(int16_t changeValue){
    if (changeValue < 0)
    {
        if (behaviourState.happyness + changeValue < 0)
            behaviourState.happyness = 0;
        else
            behaviourState.happyness += changeValue;
    }
    else
    {
        if (behaviourState.happyness + changeValue > 255)
            behaviourState.happyness = 255;
        else
            behaviourState.happyness += changeValue;
    }
}

void stimulate(){

}

// //check if bernard can be stimulated again
// uint8_t ask_stimulation(){
//     behaviourState.lastFun = millis();//set last stimulation for long term
//     if(behaviourState.readyForNewStimulation)//check if can be stimulated again
//     { 
//         behaviourState.lastStimulationTime = millis();//start timer for new stimulation
//         behaviourState.readyForNewStimulation = NO;//bernard is now not ready to be stimulated again
//         return YES;//can be stimulated
//     }
//     return NO;//can not
// }

//must be called when exterior stimulation is trigered
void reactive_emotion(uint8_t event){
    behaviourState.emotionDuration = SHORT;
    behaviourState.lastEmotionDurationSwitch = millis();

    switch (event)
    {
        case BUTTON_ID_PREV:
            ;//play 'PREV' animaton
            break;
        case BUTTON_ID_HEAD:
            react_pat_pat();//play PAT PAT
            break;
        case BUTTON_ID_NEXT:
            ;//play next
            break;
    }
}


void refresh_emotion_tab(){
    // emotion_func_t emotionTab[SHORT_EMOTION_TAB_SIZE];


    emotionTab[COLD] = get_cold();
    emotionTab[HOT] = get_hot();
    emotionTab[BRIGTH] = get_bright();
    emotionTab[SHADOW] = get_shadow();
    emotionTab[LOOK] = 0;
    emotionTab[HUMAN_AROUND] = 0;

    // emotionTab[LOOK] = get_human_position();
    // emotionTab[HUMAN_AROUND] = get_presence();

    // return emotionTab;
}

void check_vital(){
    behaviourState.lastVitalCheck = millis();

    // emotion_func_t *emotionTab = get_emotion_tab();
    refresh_emotion_tab();

    if(emotionTab[COLD])
        change_happyness(-2); 
    if(emotionTab[HOT])
        change_happyness(-2);
    if(emotionTab[BRIGTH])
        change_happyness(-2);
    if(emotionTab[SHADOW])
        change_happyness(-2);
    if(emotionTab[LOOK])
        change_happyness(0);
    if(emotionTab[HUMAN_AROUND])
        change_happyness(-10);
}
 
//add fonction in expression.c and return it with a get fnct
void short_emotion(){
    uint16_t ran;
    behaviourState.emotionDuration = SHORT;
    behaviourState.lastEmotionDurationSwitch = millis();

    refresh_emotion_tab();

    for(uint8_t i = 0; i < 20; i ++)
    {
        ran = xorshift16() % SHORT_EMOTION_TAB_SIZE ;
        if (emotionTab[ran])
            break;
    }
    if (emotionTab[ran])
        emotionTab[ran]();
    // react_heart();
}


void update_mood(void)
{
    if (behaviourState.happyness < 10)
        behaviourState.mood = VERY_SAD;
    else if (behaviourState.happyness < 90)
        behaviourState.mood = SAD;
    else if (behaviourState.happyness < 167)
        behaviourState.mood = NORMAL;
    else if (behaviourState.happyness < 246)
        behaviourState.mood = HAPPY;
    else
        behaviourState.mood = VERY_HAPPY;
}


void behaviour_update(){
    // if(millis_since(behaviourState.lastStimulationTime) > 10000)// make bernard able to be stimulated again 10sec after last stumulation
    //     behaviourState.readyForNewStimulation = YES;
    if(millis_since(behaviourState.lastFun) > 6000)//after 1min without stimulation, B is slowly geting bored
    {
        behaviourState.lastFun = millis(); 
        change_happyness(-5);
    }
    if(millis_since(behaviourState.lastVitalCheck) > 1000)//check vitals every sec
        check_vital();


    if(behaviourState.emotionDuration == LONG && millis_since(behaviourState.lastEmotionDurationSwitch) > 8000)//2sec on 10 play a short animation
        short_emotion();

    update_mood();

    // if(behaviourState.emotionDuration == SHORT && millis_since(behaviourState.lastEmotionDurationSwitch) > 2000)//rest of time, play mood
    if(behaviourState.mood != behaviourState.lastMood)
    {
        behaviourState.emotionDuration = LONG;
        behaviourState.lastEmotionDurationSwitch = millis();

    
        if(behaviourState.happyness < 10)
        {
            mood_cry_start();
        }
        else if(behaviourState.happyness < 90)
        {
            mood_sad_start();
        }
        else if(behaviourState.happyness < 170)
        {
            mood_idle_start();
        }
        else if(behaviourState.happyness < 245)
        {
            mood_happy_start();
        }
        else if(behaviourState.happyness < 255)
        {
            mood_idle_sparkle();
        }
        behaviourState.lastMood = behaviourState.mood;
    }
    eyes_update();
    head_led_update();
}

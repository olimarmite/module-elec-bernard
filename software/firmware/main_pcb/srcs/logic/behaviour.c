#include <stdint.h>

#include "behaviour.h"
#include "time.h"
#include "buttons.h"
#include "eyes_animations.h"
#include "heat.h"
#include "light.h"
#include "expressions.h"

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

void change_happyness(int8_t changeValue){
    if (changeValue < 0)
    {
        if (behaviourState.happyness + changeValue > behaviourState.happyness)
            behaviourState.happyness = 0;
        else
            behaviourState.happyness += changeValue;
    }
    else
    {
        if (behaviourState.happyness + changeValue < behaviourState.happyness)
            behaviourState.happyness = 255;
        else
            behaviourState.happyness += changeValue;
    }
}

void stimulate(){

}

//check if bernard can be stimulated again
uint8_t ask_stimulation(){
    behaviourState.lastFun = millis();//set last stimulation for long term
    if(behaviourState.readyForNewStimulation)//check if can be stimulated again
    { 
        behaviourState.lastStimulationTime = millis();//start timer for new stimulation
        behaviourState.readyForNewStimulation = NO;//bernard is now not ready to be stimulated again
        return YES;//can be stimulated
    }
    return NO;//can not
}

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
            ;//play PAT PAT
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
        change_happyness(+2);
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

    // emotion_func_t *emotionTab = get_emotion_tab();
    refresh_emotion_tab();

    for(uint8_t i = 0; i < 20; i ++)
    {
        ran = xorshift16() % SHORT_EMOTION_TAB_SIZE ;
        if (emotionTab[ran])
            break;
    }
    if (emotionTab[ran])
        emotionTab[ran]();
}



void behaviour_update(){
    if(millis_since(behaviourState.lastStimulationTime) > 10000)// make bernard able to be stimulated again 10sec after last stumulation
        behaviourState.readyForNewStimulation = YES;
    if(millis_since(behaviourState.lastFun) > 60000)//after 1min without stimulation, B is slowly geting bored
        change_happyness(-1);
    if(millis_since(behaviourState.lastVitalCheck) > 1000)//check vitals every sec
        check_vital();


    if(behaviourState.emotionDuration == LONG && millis_since(behaviourState.lastEmotionDurationSwitch) > 8000)//2sec on 10 play a short animation
        short_emotion();

    if(behaviourState.emotionDuration == SHORT && millis_since(behaviourState.lastEmotionDurationSwitch) > 2000)//rest of time, play mood
    {
        behaviourState.emotionDuration = LONG;
        behaviourState.lastEmotionDurationSwitch = millis();

        if(behaviourState.happyness < VERY_SAD)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_CRY);//is very sad;
        }
        else if(behaviourState.happyness < SAD)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_SAD);//is quite sad;
        }
        else if(behaviourState.happyness < NORMAL)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_IDLE);//is ok
        }
        else if(behaviourState.happyness < HAPPY)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_HAPPY);//is happy;
        }
        else if(behaviourState.happyness < VERY_HAPPY)
        {
            eye_play_mood(EYES_ANIMATION_REACT_SMILE_SPARKLE);//VERRY HAPPY
        }
    }
}

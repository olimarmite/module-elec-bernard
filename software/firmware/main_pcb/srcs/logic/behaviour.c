#include "behaviour.h"
#include "time.h"
#include "buttons.h"
#include "eyes_animation.h"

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
void reactive_emotion(event){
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

 
void short_emotion(){
    behaviourState.emotionDuration = SHORT;
    behaviourState.lastEmotionDurationSwitch = millis();

    emotion_func_t emotionTab[SHORT_EMOTION_TAB_SIZE];

    emotionTab[COLD] = get_cold();
    emotionTab[HOT] = get_hot();
    emotionTab[BRIGTH] = get_brigth();
    emotionTab[SHADOW] = get_shadow();
    emotionTab[LOOK] = get_human_position(); 
    emotionTab[HUMAN_AROUND] = get_presence();

    for(uint8_t i = 0; i < 20; i ++)
    {
        ran = millis() % SHORT_EMOTION_TAB_SIZE ;
        if (emotionTab[ran])
            break;
    }
    if (emotionTab[ran])
        emotionTab[ran]();
}



void behaviour_update(){
    if (millis_since(behaviourState.lastStimulationTime) > 10000)// make bernard able to be stimulated again 10sec after last stumulation
        behaviourState.readyForNewStimulation = YES;
    if (millis_since(behaviourState.lastFun) > 60000)//after 1min without stimulation, B is slowly geting bored
        change_happyness(-1);

    reactive_emotion();

    if (behaviourState.emotionDuration == LONG && millis_since(behaviourState.lastEmotionDurationSwitch) > 8000)//
        short_emotion();

    if (behaviourState.emotionDuration == SHORT && millis_since(behaviourState.lastEmotionDurationSwitch) > 2000)
    {
        behaviourState.emotionDuration = LONG;
        behaviourState.lastEmotionDurationSwitch = millis();

        if(behaviourState.happyness < VERY_SAD)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_CRY);//is very sad;
            break;
        }
        if else(behaviourState.happyness < SAD)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_SAD);//is very sad;
            break;
        }
        if else(behaviourState.happyness < NORMAL)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_IDLE);//is ok
            break;
        }
        if else(behaviourState.happyness < HAPPY)
        {
            eye_play_mood(EYES_ANIMATION_MOOD_HAPPY);//is very sad;
            break;
        }
        if else(behaviourState.happyness < VERY_HAPPY)
        {
            eye_play_mood(EYES_ANIMATION_REACT_SMILE_SPARKLE);
            break;
        }
    }
}

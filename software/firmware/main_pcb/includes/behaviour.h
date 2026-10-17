#ifndef BEHAVIOUR_H
#define BEHAVIOUR_H

#include "mmwave.h"


#define YES 1
#define NO 0
#define SHORT 1
#define LONG 0

// #define VERY_SAD 10//0-9
// #define SAD 90//10-89
// #define NORMAL 166//90-166
// #define HAPPY 245//167-245
// #define VERY_HAPPY 255//246-255


typedef void (*emotion_func_t)(void);

typedef enum
{
    VERY_SAD,//0-9
    SAD,//10-89
    NORMAL,//90-166
    HAPPY,//167-245
    VERY_HAPPY//246-255
} mood;

// reactive_emotion() events
typedef enum
{
    EVENT_BUTTON_PREV,
    EVENT_BUTTON_NEXT,
    EVENT_BUTTON_PAUSE,
    EVENT_BUTTON_HEAD,
    EVENT_HUMAN_ENTERED,
} reactive_event_t;

typedef enum
{
    COLD,
    HOT,
    BRIGTH,
    SHADOW,
    LOOK,
    LONELY,
    SHORT_EMOTION_TAB_SIZE,
} shortEmotion;

static struct behaviour_state
{
    int16_t happyness;
    uint8_t stimulation;
    // uint8_t readyForNewStimulation;
    uint8_t emotionDuration;
    uint8_t mood;
    uint8_t lastMood;
    // uint16_t lastStimulationTime;
    uint16_t lastFun;
    uint16_t lastEmotionDurationSwitch;
    uint16_t lastVitalCheck;
} behaviourState;


void behaviour_update();
void reactive_emotion(reactive_event_t event);
void change_happyness(int16_t changeValue);

emotion_func_t get_look_at_human();
emotion_func_t get_lonely();
void look_at(const ld2450_target_t *target);

#endif
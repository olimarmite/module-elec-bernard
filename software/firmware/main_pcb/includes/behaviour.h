#ifndef BEHAVIOUR_H
#define BEHAVIOUR_H


#define YES 1
#define NO 0
#define SHORT 1
#define LONG 0

#define VERY_SAD 10//0-9
#define SAD 90//10-89
#define NORMAL 166//90-166
#define HAPPY 245//167-245
#define VERY_HAPPY 255//246-255

#define SHORT_EMOTION_TAB_SIZE 5

typedef void (*emotion_func_t)(void);

typedef enum
{
    NEXT_BUTTON,
    PREV_BUTTON,
    PAT_PAT,
    SHORT_REACT_EMOTION_TAB_SIZE,
} shortReactEmotion;

typedef enum
{
    COLD,
    HOT,
    BRIGTH,
    SHADOW,
    LOOK,
    HUMAN_AROUND,
} shortEmotion;

static struct behaviour_state
{
    uint8_t happyness;
    uint8_t stimulation;
    uint8_t readyForNewStimulation;
    uint8_t emotionDuration;
    uint16_t lastStimulationTime;
    uint16_t lastFun;
    uint16_t lastEmotionDurationSwitch;
} behaviourState;



void reactive_animation();

#endif
#ifndef BEHAVIOUR_H
#define BEHAVIOUR_H

#define YES 1
#define NO 0


static struct behaviour_state
{
    uint8_t happyness;
    uint8_t stimulation;
    uint8_t readyForNewStimulation;
    uint16_t lastStimulationTime;
    uint16_t lastFun;
} behaviourState;


#define VERY_SAD 10//0-9
#define SAD 90//10-89
#define NORMAL 166//90-166
#define HAPPY 245//167-245
#define VERY_HAPPY 255//246-255

#endif
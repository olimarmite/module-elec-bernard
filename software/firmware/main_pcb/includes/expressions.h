#ifndef EXPRESSIONS_H
#define EXPRESSIONS_H

#include "eyes_animations.h"


void expressions_update();
void expressions_init();

void eye_play_mood(eyes_animations_id_t animationId);
void eye_play_react(eyes_animations_id_t animationId);

void react_cold();
void react_hot();
void react_bright();
void react_dark();
void mood_sad_start();
void mood_idle_start();
void mood_happy_start();
void react_heart();
void react_pat_pat();
void mood_cry_start();
void mood_idle_sparkle();

#endif
#ifndef EXPRESSIONS_H
#define EXPRESSIONS_H

#include "eyes_animations.h"


void expressions_update();
void expressions_init();

void eye_play_mood(eyes_animations_id_t animationId);
void eye_play_react(eyes_animations_id_t animationId);

void is_cold();


#endif
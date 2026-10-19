#ifndef EXPRESSIONS_H
#define EXPRESSIONS_H

#include "eyes_animations.h"


void expressions_update();
void expressions_init();

void eye_play_mood(eyes_animations_id_t animationId);
void eye_play_react(eyes_animations_id_t animationId);
void eye_stop_react();

void react_cold();//done
void react_hot();//done
void react_bright();//done
void react_dark();//done
void react_look_left();//done
void react_look_right();//done
void react_look_straight();
void react_too_close();//done
void react_lonely();//done
void mood_cry_start();//done
void mood_sad_start();//done
void mood_idle_start();//done
void mood_happy_start();//done
void mood_idle_sparkle();//done
void react_smile();
void react_heart();//done
void react_annoyed();
void react_pat_pat();//done
void react_next();
void react_prev();


void update_head_cheeks();

#endif
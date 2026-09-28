#ifndef EYES_H
#define EYES_H

#include <avr/io.h>

typedef struct
{
    uint8_t eye1[8]; 
    uint8_t eye2[8]; 
}
eyes_frame_t;

void eyes_init();
void eyes_animation_start();
void eyes_animation_resume();
void eyes_manual_display_frame(eyes_frame_t *frame);
void eyes_update();


#endif
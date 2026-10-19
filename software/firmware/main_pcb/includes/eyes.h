#ifndef EYES_H
#define EYES_H

#include <avr/io.h>
#include <avr/pgmspace.h>

typedef struct
{
    uint8_t eye1[8]; 
    uint8_t eye2[8]; 
}
eyes_frame_t;

typedef struct
{
    uint16_t duration;
    uint8_t intensity;
    eyes_frame_t const *frame;
} keyframe_t;

typedef struct {
    keyframe_t const *keyframes;
    uint8_t framesCount;
    uint8_t useProgmem;
} animation_t;

typedef enum {
    ANIMATION_MODE_LOOP,
    ANIMATION_MODE_SINGLE,
} animation_mode_t;

void eyes_init();
// void eyes_animation_start();
// void eyes_animation_resume();
// void eyes_manual_display_frame(eyes_frame_t *frame);
void eyes_animation_play(
    animation_t const *animation,
    animation_mode_t animationMode,
    uint8_t layer
);

uint8_t is_animation_finished(uint8_t layer);
void eyes_update();
void eyes_animation_stop(uint8_t layer);


#endif
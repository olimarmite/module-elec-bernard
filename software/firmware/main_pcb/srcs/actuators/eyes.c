#include "deltatime.h"
#include "uart.h"
#include "max7219.h"
#include "spi.h"
#include "utils.h"

#include <stdint.h>
#include <util/delay.h>

#include <avr/pgmspace.h>

#include "eyes.h"


typedef struct
{
    uint16_t duration;
    eyes_frame_t *frame;
} keyframe_t;

typedef struct {
    uint16_t animationTick;
    uint8_t keyframeId;
    uint8_t frameCount; 
    keyframe_t *frames;
} animation_player_t;

typedef enum
{
    EYES_MODE_UNINITIALIZED,
    EYES_MODE_MANUAL,
    EYES_MODE_ANIMATION_PLAYING,
    EYES_MODE_ANIMATION_PAUSE,
} eyes_mode_t;

typedef struct
{
    eyes_mode_t mode;
    animation_player_t currentAnimation;
}
eyes_state_t;

eyes_state_t eyes_module_state;


eyes_frame_t matrixAnimation[3] = {
          {
            
                {
                    0b10000001,
                    0b01000010,
                    0b00100100,
                    0b00011000,
                    0b00011000,
                    0b00100100,
                    0b01000010,
                    0b10000001},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
          {
            
                {
                    0b00000000,
                    0b00000000,
                    0b00000000,
                    0b11111111,
                    0b11111111,
                    0b00000000,
                    0b00000000,
                    0b00000000},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
        {
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                  
            }
        };



keyframe_t frames[] = {{
    1000,
    &matrixAnimation[0],
},
{
    1000,
    &matrixAnimation[1],
},
{
    1000,
    &matrixAnimation[0],
},
{
    1000,
    &matrixAnimation[1],
},
{
    1000,
    &matrixAnimation[0],
},
{
    1000,
    &matrixAnimation[2],
}
};


static void display_frame_eyes(eyes_frame_t *frame)
{
    for (uint8_t row = 0; row < 8; row++)
    {
        MAX7219_transmission_start();
        MAX7219_transmission_send(row + 1, frame->eye1[row]);
        MAX7219_transmission_send(row + 1, frame->eye2[row]);
        MAX7219_transmission_stop();
    }
}



static void animation_player_update(animation_player_t *animationPlayer)
{
    animationPlayer->animationTick += deltaTime_get();
    if ((animationPlayer->animationTick)  > frames[animationPlayer->keyframeId].duration)
    {
        animationPlayer->animationTick = 0;
        animationPlayer->keyframeId = (animationPlayer->keyframeId + 1 ) % animationPlayer->frameCount;
        const keyframe_t *keyframe = &animationPlayer->frames[animationPlayer->keyframeId];

        display_frame_eyes(keyframe->frame);
        // update_multi_matrix(animationPlayer->frames[animationPlayer->keyframeId].frame, 2, sizeof(matrixAnimation[0][0]));        
    }
    
}


static void animation_player_init(
        animation_player_t *animationPlayer,
        keyframe_t *animationFrames,
        uint8_t frameCount
    )
{
    animationPlayer->animationTick = 0;
    animationPlayer->keyframeId = 0;
    animationPlayer->frameCount = frameCount;
    animationPlayer->frames = animationFrames;
}

// API ---------- 


void eyes_init()
{
    animation_player_init(&eyes_module_state.currentAnimation, frames, ARRAY_SIZE(frames));
    eyes_animation_start();
}

void eyes_animation_start()
{
    eyes_module_state.currentAnimation.keyframeId = 0;
    eyes_module_state.currentAnimation.animationTick = 0;
    eyes_module_state.mode = EYES_MODE_ANIMATION_PLAYING;
}

void eyes_animation_resume()
{
    eyes_module_state.mode = EYES_MODE_ANIMATION_PLAYING;
}

void eyes_manual_display_frame(eyes_frame_t *frame)
{
    display_frame_eyes(frame);
    eyes_module_state.mode = EYES_MODE_MANUAL;
}

void eyes_update()
{
    if (eyes_module_state.mode == EYES_MODE_ANIMATION_PLAYING)
    {
        animation_player_update(&eyes_module_state.currentAnimation);
    }
}
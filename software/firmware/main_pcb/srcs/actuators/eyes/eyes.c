#include <util/delay.h>
#include <avr/pgmspace.h>

#include "deltatime.h"
#include "max7219.h"

#include "eyes.h"
#include "eyes_animations.h"


typedef enum
{
    ANIMATION_PLAYING,
    ANIMATION_STOPPED,
    ANIMATION_FINISHED,
} animation_player_status_t;


typedef struct {
    uint16_t animationTick;
    uint8_t keyframeId;
    uint16_t currentDuration;
    animation_t const *animation;
    animation_mode_t animationMode;
    animation_player_status_t animationStatus;
} animation_player_t;

typedef struct
{
    animation_player_t currentAnimation;
}
eyes_state_t;

eyes_state_t eyes_module_state;
        

static void display_frame_eyes_prgm(eyes_frame_t const *frame)
{
    uint8_t eyeData;

    for (uint8_t row = 0; row < 8; row++)
    {
        MAX7219_transmission_start();
        eyeData =  pgm_read_byte_near(frame->eye1 + row);
        MAX7219_transmission_send(row + 1, eyeData);
        eyeData =  pgm_read_byte_near(frame->eye2 + row);
        MAX7219_transmission_send(row + 1, eyeData);
        MAX7219_transmission_stop();
    }
}

static void display_frame_eyes(eyes_frame_t const *frame)
{

    for (uint8_t row = 0; row < 8; row++)
    {
        MAX7219_transmission_start();
        MAX7219_transmission_send(row + 1, frame->eye1[row]);
        MAX7219_transmission_send(row + 1, frame->eye2[row]);
        MAX7219_transmission_stop();
    }
}

static void animation_player_update_keyframe(animation_player_t *animationPlayer)
{
    if (animationPlayer->animation->useProgmem)
    {
        animationPlayer->currentDuration = pgm_read_word_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].duration);
        uint8_t intensity = pgm_read_byte_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].intensity);
        MAX7219_transmission_start();
        MAX7219_transmission_send(MAX7219_REG_INTENSITY, (intensity & 0xF0) >> 4);
        MAX7219_transmission_send(MAX7219_REG_INTENSITY, intensity & 0x0F);
        MAX7219_transmission_stop();
        display_frame_eyes_prgm(pgm_read_ptr_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].frame));
    }
    else {
        animationPlayer->currentDuration = animationPlayer->animation->keyframes[animationPlayer->keyframeId].duration;
        uint8_t intensity = animationPlayer->animation->keyframes[animationPlayer->keyframeId].intensity;
        MAX7219_transmission_start();
        MAX7219_transmission_send(MAX7219_REG_INTENSITY, (intensity & 0xF0) >> 4);
        MAX7219_transmission_send(MAX7219_REG_INTENSITY, intensity & 0x0F);
        MAX7219_transmission_stop();
        display_frame_eyes(animationPlayer->animation->keyframes[animationPlayer->keyframeId].frame);
        
    }
}

static void animation_player_update(animation_player_t *animationPlayer)
{
    if (animationPlayer->animationStatus != ANIMATION_PLAYING)
    {
        return;
    }
    animationPlayer->animationTick += deltaTime_get();
    if ((animationPlayer->animationTick)  > animationPlayer->currentDuration)
    {
        animationPlayer->animationTick = 0;

        if (animationPlayer->keyframeId + 1 >= animationPlayer->animation->framesCount)
        {
                switch (animationPlayer->animationMode)
                {
                    case ANIMATION_MODE_LOOP:
                        animationPlayer->keyframeId = 0;
                        break;
                    case ANIMATION_MODE_SINGLE:
                        animationPlayer->animationStatus = ANIMATION_FINISHED;
                        break;
                }
        }
        else
        {
            animationPlayer->keyframeId ++;
        }
        animation_player_update_keyframe(animationPlayer);
    }
}

static void animation_player_init(
        animation_player_t *animationPlayer,
        animation_t const *animation,
        animation_mode_t animationMode
    )
{
    animationPlayer->keyframeId = 0;
    animationPlayer->animationTick = 0;
    animationPlayer->currentDuration = 0;
    animationPlayer->animation = animation;
    animationPlayer->animationMode = animationMode;
    animationPlayer->animationStatus = ANIMATION_STOPPED;
}


// API ---------- 

void eyes_animation_start()
{
    eyes_module_state.currentAnimation.keyframeId = 0;
    eyes_module_state.currentAnimation.animationTick = 0;
    eyes_module_state.currentAnimation.animationStatus = ANIMATION_PLAYING;
    animation_player_update_keyframe(&eyes_module_state.currentAnimation);
}

void eyes_animation_stop()
{
    eyes_module_state.currentAnimation.animationStatus = ANIMATION_STOPPED;
}

void eyes_animation_resume()
{
    eyes_module_state.currentAnimation.animationStatus = ANIMATION_PLAYING;
}

void eyes_manual_display_frame(eyes_frame_t *frame)
{
    eyes_animation_stop();
    display_frame_eyes(frame);
}

void eyes_update()
{
    animation_player_update(&eyes_module_state.currentAnimation);
}

void eyes_animation_play(
    animation_t const *animation,
    animation_mode_t animationMode
)
{
    animation_player_init(&eyes_module_state.currentAnimation, animation, animationMode);
    eyes_animation_start();
}

void eyes_init()
{
    eyes_animation_play(&eyeAnimationMap[EYES_ANIMATION_IDLE], ANIMATION_MODE_LOOP);
}


#include <util/delay.h>
#include <avr/pgmspace.h>

#include "deltatime.h"
#include "max7219.h"

#include "eyes.h"


typedef enum
{
    ANIMATION_STOPPED,
    ANIMATION_PLAYING,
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
    animation_player_t layer1Animation;
    animation_player_t layer2Animation;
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

static void animation_player_update_keyframe(animation_player_t *animationPlayer, uint8_t display)
{
    if (animationPlayer->animation->useProgmem)
    {
        animationPlayer->currentDuration = pgm_read_word_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].duration);
        if (display)
        {
            uint8_t intensity = pgm_read_byte_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].intensity);
            MAX7219_transmission_start();
            MAX7219_transmission_send(MAX7219_REG_INTENSITY, (intensity & 0xF0) >> 4);
            MAX7219_transmission_send(MAX7219_REG_INTENSITY, intensity & 0x0F);
            MAX7219_transmission_stop();
            display_frame_eyes_prgm(pgm_read_ptr_near(&animationPlayer->animation->keyframes[animationPlayer->keyframeId].frame));
        }
    }
    else {
        animationPlayer->currentDuration = animationPlayer->animation->keyframes[animationPlayer->keyframeId].duration;
        if (display)
        {
            uint8_t intensity = animationPlayer->animation->keyframes[animationPlayer->keyframeId].intensity;
            MAX7219_transmission_start();
            MAX7219_transmission_send(MAX7219_REG_INTENSITY, (intensity & 0xF0) >> 4);
            MAX7219_transmission_send(MAX7219_REG_INTENSITY, intensity & 0x0F);
            MAX7219_transmission_stop();
            display_frame_eyes(animationPlayer->animation->keyframes[animationPlayer->keyframeId].frame);
        }
    }
}

static void animation_player_update(animation_player_t *animationPlayer, uint8_t display)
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
        animation_player_update_keyframe(animationPlayer, display);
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

static void animation_player_start(animation_player_t *animationPlayer, uint8_t display)
{
    animationPlayer->keyframeId = 0;
    animationPlayer->animationTick = 0;
    animationPlayer->animationStatus = ANIMATION_PLAYING;
    animation_player_update_keyframe(animationPlayer, display);
}

// void eyes_animation_stop()
// {
//     eyes_module_state.layer1Animation.animationStatus = ANIMATION_STOPPED;
// }

// void eyes_animation_resume()
// {
//     eyes_module_state.layer1Animation.animationStatus = ANIMATION_PLAYING;
// }

// void eyes_manual_display_frame(eyes_frame_t *frame)
// {
//     // eyes_animation_stop();
//     // display_frame_eyes(frame);
// }

uint8_t is_animation_finished(uint8_t layer)
{
    animation_player_t *layer1 = &eyes_module_state.layer1Animation;
    animation_player_t *layer2 = &eyes_module_state.layer2Animation;

    switch (layer)
    {
    case 0:
        return (layer1->animationStatus == ANIMATION_FINISHED);
    case 1:
        return (layer2->animationStatus == ANIMATION_FINISHED);
    default:
        break;
    }
    return 0;
}

void eyes_update()
{
    animation_player_t *layer1 = &eyes_module_state.layer1Animation;
    animation_player_t *layer2 = &eyes_module_state.layer2Animation;

    if (layer2->animationStatus == ANIMATION_PLAYING)
    {
        animation_player_update(layer2, 1);
        animation_player_update(layer1, 0);

        if (layer2->animationStatus == ANIMATION_FINISHED && layer1->animationStatus == ANIMATION_PLAYING)
        {
            animation_player_update_keyframe(layer1, 1);
        }
        return;
    }
    animation_player_update(layer1, 1);
}

void eyes_animation_stop(uint8_t layer)
{
    animation_player_t *layer1 = &eyes_module_state.layer1Animation;
    animation_player_t *layer2 = &eyes_module_state.layer2Animation;

    switch (layer) {
        case 0:
            layer1->animationStatus = ANIMATION_STOPPED;
            break;
        case 1:
            if (layer2->animationStatus != ANIMATION_PLAYING)
                break;
            layer2->animationStatus = ANIMATION_FINISHED;
            // Show layer 0 again
            if (layer1->animationStatus == ANIMATION_PLAYING)
                animation_player_update_keyframe(layer1, 1);
            break;
        default:
            break;
    }
}

void eyes_animation_play(
    animation_t const *animation,
    animation_mode_t animationMode,
    uint8_t layer
)
{ 
    switch (layer) {
        case 0:
            animation_player_init(&eyes_module_state.layer1Animation, animation, animationMode);
            animation_player_start(&eyes_module_state.layer1Animation,
                eyes_module_state.layer2Animation.animationStatus != ANIMATION_PLAYING);
            break;
        case 1:
            animation_player_init(&eyes_module_state.layer2Animation, animation, animationMode);
            animation_player_start(&eyes_module_state.layer2Animation, 1);
            break;
        default:
            break;
    }
}


void eyes_init()
{
    // eyes_animation_play(&eyeAnimationMap[EYES_ANIMATION_MOOD_IDLE], ANIMATION_MODE_LOOP, 0);
}

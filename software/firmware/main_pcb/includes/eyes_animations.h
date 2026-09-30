#ifndef EYES_ANIMATION_H
# define EYES_ANIMATION_H

#include "eyes.h"

typedef enum {
  EYES_ANIMATION_HAPPY,
  EYES_ANIMATION_IDLE,
  EYES_ANIMATION_COUNT,
} eyes_animations_id_t;

extern const animation_t eyeAnimationMap[EYES_ANIMATION_COUNT];

# endif

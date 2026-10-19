#include <stdint.h>
#include <stddef.h>
#include "behaviour.h"
#include "expressions.h"
#include "mmwave.h"

#define LOOK_X_THRESHOLD 200    // mm, dead zone in front of the sensor
#define TOO_CLOSE_Y_THRESHOLD 300 // mm, closer than this = too close
#define MAX_Y_THRESHOLD 2000    // mm, further than this = ignored

typedef enum
{
    LOOK_STRAIGHT,
    LOOK_LEFT,
    LOOK_RIGHT,
} look_direction_t;

// Indexed by look_direction_t
static const emotion_func_t lookReactions[] = {react_look_straight, react_look_left, react_look_right};
static look_direction_t lastLookDirection = LOOK_STRAIGHT;

static look_direction_t get_look_direction(const ld2450_target_t *target){
    if (target->xDistance < -LOOK_X_THRESHOLD)
        return LOOK_LEFT;
    if (target->xDistance > LOOK_X_THRESHOLD)
        return LOOK_RIGHT;
    return LOOK_STRAIGHT;
}

// Look toward the target, only when the direction changes
void look_at(const ld2450_target_t *target){
    if (target == NULL)
        return;
    look_direction_t lookDirection = get_look_direction(target);
    if (lookDirection == lastLookDirection)
        return;
    lastLookDirection = lookDirection;
    lookReactions[lookDirection]();
}

// React to the nearest target: too close, or look left / right
emotion_func_t get_human_too_close(){
    const ld2450_target_t *closestTarget = mmwave_get_closest_target();

    if (closestTarget == NULL || closestTarget->yDistance > MAX_Y_THRESHOLD)
        return 0;
    if (closestTarget->yDistance < TOO_CLOSE_Y_THRESHOLD)
        return react_too_close;
    return 0;
    
    // look_direction_t lookDirection = get_look_direction(closestTarget);
    // // if (lookDirection == LOOK_STRAIGHT)
        // return 0;
    // return lookReactions[lookDirection];
}

// Nobody in range: lonely
emotion_func_t get_lonely(){
    const ld2450_target_t *closestTarget = mmwave_get_closest_target();

    if (closestTarget == NULL || closestTarget->yDistance > MAX_Y_THRESHOLD)
        return react_lonely;
    return 0;
}

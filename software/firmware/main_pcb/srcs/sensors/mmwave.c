#include <stddef.h>
#include "ld2450.h"
#include "uart.h"
#include "time.h"

#define HUMAN_DISAPPEAR_DELAY_MS 1000 // ms, nobody seen this long = human left
#define MOVING_SPEED_THRESHOLD_CM_S 10 // cm/s, faster than this = moving

static struct
{
    volatile uint8_t frameReady;
    ld2450_state_t internalLd2450State; // Raw data, need to be converted
    ld2450_frame_t exposedFrame; // Converted, frame exploitable
    uint8_t isHumanPresent;
    uint16_t lastHumanSeenTime;
    // Event, cleared when read
    uint8_t humanEnteredEvent;

} mmwaveState;

void mmwave_init()
{
    ld2450_init();
}

#ifdef MMWAVE_DEBUG
static void uart_print_target(const char *name, const ld2450_target_t *target)
{
    uart_printstr("  ");
    uart_printstr(name);
    uart_printstr(" : ");

    if (target->xDistance == 0 && target->yDistance == 0 && target->speed == 0 && target->distanceResolution == 0)
    {
        uart_printstr("aucune cible\r\n");
        return;
    }

    uart_printstr("x=");
    uart_print_signed_nbr(target->xDistance);
    uart_printstr("mm  y=");
    uart_print_signed_nbr(target->yDistance);
    uart_printstr("mm  v=");
    uart_print_signed_nbr(target->speed);
    uart_printstr("cm/s  res=");
    uart_print_nbr(target->distanceResolution);
    uart_printstr("mm\r\n");
}

// Cost a bit of time, for debug purpose
void mmwave_print_status(void)
{
    const ld2450_frame_t *frame = &mmwaveState.exposedFrame;

    uart_printstr("[LD2450]\r\n");
    uart_print_target("Cible 1", &frame->target1);
    uart_print_target("Cible 2", &frame->target2);
    uart_print_target("Cible 3", &frame->target3);
}
#endif


static uint32_t distance_squared(const ld2450_target_t *target)
{
    return (int32_t)target->xDistance * target->xDistance + (int32_t)target->yDistance * target->yDistance;
}

static uint16_t absolute_speed(const ld2450_target_t *target)
{
    return target->speed < 0 ? -target->speed : target->speed;
}

// Return the closest target, or NULL if none (empty slot = x 0, y 0)
const ld2450_target_t *mmwave_get_closest_target(void)
{
    const ld2450_target_t *closestTarget = NULL;
    const ld2450_target_t *target = &mmwaveState.exposedFrame.target1;

    for (uint8_t i = 0; i < 3; i++, target++)
    {
        if (distance_squared(target) == 0)
            continue;
        if (closestTarget == NULL || distance_squared(target) < distance_squared(closestTarget))
            closestTarget = target;
    }
    return closestTarget;
}

// Return the fastest target, or NULL if none
const ld2450_target_t *mmwave_get_fastest_target(void)
{
    const ld2450_target_t *fastestTarget = NULL;
    const ld2450_target_t *target = &mmwaveState.exposedFrame.target1;

    for (uint8_t i = 0; i < 3; i++, target++)
    {
        if (distance_squared(target) == 0)
            continue;
        if (fastestTarget == NULL || absolute_speed(target) > absolute_speed(fastestTarget))
            fastestTarget = target;
    }
    return fastestTarget;
}

// Return 1 once if a human appeared while nobody was there
uint8_t mmwave_human_entered(void)
{
    uint8_t humanEntered = mmwaveState.humanEnteredEvent;

    mmwaveState.humanEnteredEvent = 0;
    return humanEntered;
}

// Return 1 while a target is moving
uint8_t mmwave_is_target_moving(void)
{
    const ld2450_target_t *fastestTarget = mmwave_get_fastest_target();

    return fastestTarget != NULL && absolute_speed(fastestTarget) > MOVING_SPEED_THRESHOLD_CM_S;
}

// TODO, probablement ajouter une moyenne sur les 3 derniers
void mmwave_update()
{
    if (mmwaveState.frameReady == 1)
    {
        ld2450_decode_frame(&mmwaveState.internalLd2450State.frame, &mmwaveState.exposedFrame);
        mmwaveState.frameReady = 0;

        const ld2450_target_t *fastestTarget = mmwave_get_fastest_target();

        if (fastestTarget != NULL)
        {
            if (!mmwaveState.isHumanPresent)
                mmwaveState.humanEnteredEvent = 1;
            mmwaveState.isHumanPresent = 1;
            mmwaveState.lastHumanSeenTime = millis();
        }
        else if (millis_since(mmwaveState.lastHumanSeenTime) > HUMAN_DISAPPEAR_DELAY_MS)
            mmwaveState.isHumanPresent = 0;
#ifdef MMWAVE_DEBUG
        mmwave_print_status();
#endif
    }
}


// TODO: Maybe move this to lib part ? idk
void __attribute__((__signal__, __used__)) USART2_RX_vect(void)
{
    uint8_t data = UDR2; // Read to desactivate the interrupt
    if (mmwaveState.frameReady)
    {
        return;
    }

    if (ld2450_parse_byte(&mmwaveState.internalLd2450State, data))
    {
        mmwaveState.frameReady = 1;
    }
}
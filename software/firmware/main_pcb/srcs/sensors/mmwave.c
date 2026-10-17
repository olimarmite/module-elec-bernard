#include <stddef.h>
#include "ld2450.h"
#include "uart.h"

static struct
{
    volatile uint8_t frameReady;
    ld2450_state_t internalLd2450State; // Raw data, need to be converted
    ld2450_frame_t exposedFrame; // Converted, frame exploitable

} mmwaveState;

void mmwave_init()
{
    ld2450_init();
    mmwaveState.internalLd2450State.cursor = 0;
    mmwaveState.frameReady = 0;
    mmwaveState.exposedFrame.target1.xDistance = 0;
    mmwaveState.exposedFrame.target1.yDistance = 0;
    mmwaveState.exposedFrame.target2.xDistance = 0;
    mmwaveState.exposedFrame.target2.yDistance = 0;
    mmwaveState.exposedFrame.target3.xDistance = 0;
    mmwaveState.exposedFrame.target3.yDistance = 0;
}

#ifdef MMWAVE_DEBUG
static void uart_print_target(const char *name, const ld2450_target_t *t)
{
    uart_printstr("  ");
    uart_printstr(name);
    uart_printstr(" : ");

    if (t->xDistance == 0 && t->yDistance == 0 && t->speed == 0 && t->distanceResolution == 0)
    {
        uart_printstr("aucune cible\r\n");
        return;
    }

    uart_printstr("x=");
    uart_print_signed_nbr(t->xDistance);
    uart_printstr("mm  y=");
    uart_print_signed_nbr(t->yDistance);
    uart_printstr("mm  v=");
    uart_print_signed_nbr(t->speed);
    uart_printstr("cm/s  res=");
    uart_print_nbr(t->distanceResolution);
    uart_printstr("mm\r\n");
}

// Cost a bit of time, for debug purpose
void mmwave_print_status(void)
{
    const ld2450_frame_t *f = &mmwaveState.exposedFrame;

    uart_printstr("[LD2450]\r\n");
    uart_print_target("Cible 1", &f->target1);
    uart_print_target("Cible 2", &f->target2);
    uart_print_target("Cible 3", &f->target3);
}
#endif


// TODO, probablement ajouter une moyenne sur les 3 derniers, ou delay de disparition etc
void mmwave_update()
{
    if (mmwaveState.frameReady == 1)
    {
        ld2450_decode_frame(&mmwaveState.internalLd2450State.frame, &mmwaveState.exposedFrame);
        mmwaveState.frameReady = 0;
#ifdef MMWAVE_DEBUG
        mmwave_print_status();
#endif
    }
}


static uint32_t distance_sq(const ld2450_target_t *t)
{
    return (int32_t)t->xDistance * t->xDistance + (int32_t)t->yDistance * t->yDistance;
}

// Return the closest target, or NULL if none (empty slot = x 0, y 0)
const ld2450_target_t *mmwave_get_closest_target(void)
{
    const ld2450_target_t *closest = NULL;
    const ld2450_target_t *t = &mmwaveState.exposedFrame.target1;

    for (uint8_t i = 0; i < 3; i++, t++)
    {
        if (distance_sq(t) == 0)
            continue;
        if (closest == NULL || distance_sq(t) < distance_sq(closest))
            closest = t;
    }
    return closest;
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
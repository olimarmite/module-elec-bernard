#ifndef LINK_H
#define LINK_H

#include <stdint.h>
#include "bonus_link_protocol.h"

/* Link to the main board (bonus_link_protocol.h). One frame at a time: it
 * is sent a byte per link_service_update() call, then waits for the main's ACK
 * (given up after LINK_ACK_TIMEOUT ms). */

#define LINK_ACK_TIMEOUT 1000 // ms
#define LINK_COMMAND_MAX_PAYLOAD 64 // longer frames from the main are dropped

// Frame from the main: PLAY, PAUSE, NEXT, PREV, VOLUME (payload[0])...
typedef struct
{
    main_frame_type_t type;
    uint8_t len;
    uint8_t payload[LINK_COMMAND_MAX_PAYLOAD];
} link_command_t;

void link_init(void);
void link_service_update(void); // main loop, often
uint8_t link_busy(void); // a frame is being sent or waits for its ACK

// Return 0 (frame dropped) while busy
uint8_t link_send(bonus_frame_type_t type, const void *payload, uint8_t len);
uint8_t link_log(const char *str); // FORWARD: text relayed to the PC by the main
uint8_t link_log_ln(const char *str); // same, followed by "\r\n"

// Last command from the main, kept until cleared (the next ones wait meanwhile)
uint8_t link_has_command(void);
const link_command_t *link_get_command(void);
void link_clear_command(void);

#endif

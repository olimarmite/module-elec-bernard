#ifndef BONUS_API_H
#define BONUS_API_H

#include <stdint.h>
#include "bonus_link.h"

void bonus_api_init(void);
void bonus_api_tick(void);

// Last media frame from the bonus board (MUSIC_STATE, SD_CARD_INSERTED / REMOVED), kept
// until cleared (a newer one replaces it). FORWARD is handled by bonus_api_tick()
uint8_t bonus_api_has_received(void);
const bonus_link_frame_t *bonus_api_get_received(void);
void bonus_api_clear_received(void);

void bonus_api_send_play(void);
void bonus_api_send_pause(void);
void bonus_api_send_next(void);
void bonus_api_send_previous(void);
void bonus_api_send_volume(uint8_t volume);

#endif

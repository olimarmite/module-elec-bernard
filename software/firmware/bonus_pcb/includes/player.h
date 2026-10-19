#ifndef PLAYER_H
#define PLAYER_H

#include <stdint.h>
#include "playlist.h"

/* Plays the card tracks (playlist.h) into the I2S ring, one after the
 * other, from the start again after the last one. PCM 16-bit mono little
 * endian, sent to both I2S slots (the amp is PBTL, mono). */

uint8_t player_start(uint8_t track); // 1 if the track starts (playlist opened before)
void player_stop(void);
void player_update(void);            // main loop: keeps the I2S ring full
uint8_t player_playing(void);        // 0 when stopped or after a card error
uint8_t player_track(void);
const playlist_entry_t *player_entry(void); // the track being played (title, artist...)

#endif

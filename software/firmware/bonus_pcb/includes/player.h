#ifndef PLAYER_H
#define PLAYER_H

#include <stdint.h>
#include "playlist.h"

/* Plays the card tracks (playlist.h) into the I2S ring, one after the
 * other, from the start again after the last one. PCM 16-bit mono little
 * endian, sent to both I2S slots (the amp is PBTL, mono). Silence when
 * paused or stopped. The card stream is open only while playing: paused or
 * stopped, the card is free for other commands. */

typedef enum : uint8_t {
    PLAYER_STOPPED = 0, // no track: no card, card error or removed
    PLAYER_PLAYING = 1,
    PLAYER_PAUSED = 2,
} player_status_t;

uint8_t player_start(uint8_t track, player_status_t status); // 1 if the track is loaded (playlist opened before)
void player_stop(void);
void player_pause(void);
void player_resume(void);
void player_next(void);     // wraps, keeps playing / paused
void player_previous(void); // wraps, keeps playing / paused
void player_update(void);   // main loop: keeps the I2S ring full

player_status_t player_status(void);
uint8_t player_track(void);
const playlist_entry_t *player_entry(void); // the track loaded (title, artist...)
uint16_t player_position(void);             // s from the start of the track

#endif

#ifndef MEDIA_H
#define MEDIA_H

#include <stdint.h>
#include "i2c.h"

/* The bonus as a media source for the main board:
 *   - commands from the main (PLAY, PAUSE, NEXT, PREV, VOLUME) to the player
 *   - MUSIC_STATE to the main on every change and every MEDIA_STATE_PERIOD
 *   - SD_CARD_INSERTED / SD_CARD_REMOVED to the main: the card is checked
 *     every MEDIA_CARD_CHECK (removed while playing: seen at once, the
 *     stream stops), opened again while there is none
 * Starts paused on the first track: the main decides when it plays. */

#define MEDIA_STATE_PERIOD 1000 // ms
#define MEDIA_CARD_CHECK 1000   // ms
#define MEDIA_DEFAULT_VOLUME 85 // link scale: -40 dB until the main sends one

void media_update(void);   // main loop
uint8_t media_volume(void); // DIG_VOL for the amp, under the caps
// Volume and bass shelf (BQ4) to the amp, in the safe order. ampRestarted:
// 1 after an amp start-up (the shelf is written whatever it was)
i2c_error_t media_apply_volume(uint8_t ampRestarted);

#endif

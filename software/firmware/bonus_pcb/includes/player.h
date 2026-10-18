#ifndef PLAYER_H
#define PLAYER_H

#include <stdint.h>

/* Plays the tracks of a raw SD card written by tools/sdcard.py:
 *   LBA 0      header "BRNRDSD1", version, track count, sample rate,
 *              directory sectors, total sectors, CRC-32 of the entries
 *   LBA 1..63  128-byte entries: start LBA, WAV size, PCM data offset,
 *              PCM data size, duration ms, title (40), artist (36), album (32)
 *              ASCII NUL padded (version 1: 64-byte entries, a 44-byte name)
 *   LBA 64..   the WAV files, each starting on a sector
 * Every track must be RIFF/WAVE PCM 16-bit mono at the I2S rate; any
 * other track is skipped. The playlist loops.
 *
 * The card is read continuously (CMD18) into a 2 KB ring (~24 ms) from
 * player_service(), a few bytes per call; the samples are taken by
 * player_next() when the I2S ring needs them. */

#define PLAYER_RING_SIZE 2048 // power of 2

uint8_t player_init(void);    // reads the directory, prints it; returns the track count (0 = no usable card)
void player_service(void);    // main loop, often: keeps the ring filled
uint8_t player_next(int16_t *sample); // 0 = nothing to play (silence)
uint8_t player_produce(uint8_t max_frames); // bulk: writes up to max frames to I2S, returns how many
void player_skip(int8_t delta);       // +1 next track, -1 previous (wraps)
void player_goto(uint8_t index);      // 0-based, ignored if out of range
void player_toggle_pause(void);
void player_check_card(void); // once per second: a card removed while paused is seen at once
void player_stop(void);       // release the card (another source takes over)
void player_restart(void);    // play the current track again from its start
uint8_t player_count(void);
uint8_t player_playable(void); // a playlist is loaded and not every track failed (card removed?)
uint8_t player_track(void);   // 0-based index of the track being played
uint16_t player_seconds(void); // position in the current track
uint8_t player_paused(void);
uint8_t player_started(void); // changes when a track starts playing (its WAV header was accepted)
void player_info(const char **title, const char **artist, uint32_t *duration_ms); // current track
uint16_t player_fill(void);   // bytes in the ring
uint8_t player_take_starved(void);

#endif

#ifndef BONUS_LINK_PROTOCOL_H
#define BONUS_LINK_PROTOCOL_H

#include <stdint.h>

/* Main <-> bonus board link. Main USART1 (J10) <-> bonus USART0 (J1),
 * 250000 8N1.
 *
 * DUPLICATED in main_pcb lib/includes/bonus_link.h: keep both in sync
 * (values, struct layout), the two boards must agree byte for byte.
 *
 *   frame: SOF | type | len | payload[len]
 *
 * Bonus -> main frames are ACKed by the main (one ACK byte, outside any
 * frame), the bonus sends the next one only after it. Main -> bonus commands
 * are not ACKed: the bonus answers with a MUSIC_STATE. */

#define BONUS_LINK_BAUD 250000UL
#define BONUS_LINK_SOF 0xA5
#define BONUS_LINK_ACK 0x06
#define BONUS_LINK_MAX_PAYLOAD 140

// Bonus -> main
typedef enum : uint8_t {
    BONUS_FRAME_FORWARD = 0x01,         // console text for the PC
    BONUS_FRAME_SD_CARD_INSERTED = 0x02, // no payload: a playable card is there
    BONUS_FRAME_MUSIC_STATE = 0x03,     // bonus_music_state_t
    BONUS_FRAME_SD_CARD_REMOVED = 0x04,  // no payload: the card is gone (or unreadable)
} bonus_frame_type_t;

// Main -> bonus
typedef enum : uint8_t {
    MAIN_FRAME_FORWARD = 0x81,          // PC text for the bonus console
    MAIN_FRAME_PLAY = 0x82,
    MAIN_FRAME_PAUSE = 0x83,
    MAIN_FRAME_NEXT = 0x84,
    MAIN_FRAME_PREV = 0x85,
    MAIN_FRAME_VOLUME = 0x86,           // uint8_t, 0 = mute .. 255 = loudest
} main_frame_type_t;

// bonus_music_state_t.status
enum {
    BONUS_MUSIC_NO_MEDIA = 0,
    BONUS_MUSIC_PLAYING = 1,
    BONUS_MUSIC_PAUSED = 2,
};

typedef struct __attribute__((packed)) {
    uint8_t status;
    uint16_t position; // s
    uint16_t duration; // s
    char title[64];
    char artist[64];
} bonus_music_state_t;

_Static_assert(sizeof(bonus_music_state_t) <= BONUS_LINK_MAX_PAYLOAD,
               "bonus_music_state_t bigger than BONUS_LINK_MAX_PAYLOAD");

#endif

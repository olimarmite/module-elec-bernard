#ifndef BONUS_LINK_H
#define BONUS_LINK_H

#include <stdint.h>

/* Link to the bonus board on USART1 (J10), 250000 8N1.
 *
 *   frame: SOF | type | len | payload[len]
 *
 * Bonus -> main frames are ACKed by the main (one ACK byte per frame), the
 * bonus sends the next one only after it. Main -> bonus commands are not
 * ACKed: the bonus answers with a MUSIC_STATE. */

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
    MAIN_FRAME_VOLUME = 0x86,           // uint8_t
} main_frame_type_t;

typedef struct __attribute__((packed)) {
    uint8_t status;
    uint16_t position; // s
    uint16_t duration; // s
    char title[64];
    char artist[64];
} bonus_music_state_t;

typedef struct {
    bonus_frame_type_t type;
    uint8_t len;
    union {
        uint8_t payload[BONUS_LINK_MAX_PAYLOAD];
        bonus_music_state_t musicState;
    };
} bonus_link_frame_t;

typedef struct {
    uint8_t step;
    uint8_t cursor;
    bonus_link_frame_t frame;
} bonus_link_parser_t;

void bonus_link_init(void);
uint8_t bonus_link_parse_byte(bonus_link_parser_t *parser, uint8_t data);
void bonus_link_send(main_frame_type_t type, const void *payload, uint8_t len);
void bonus_link_send_ack(void);

#endif

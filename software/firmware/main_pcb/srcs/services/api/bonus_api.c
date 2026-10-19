#include "bonus_api.h"
#include "bonus_link.h"
#include "uart.h"
#include <avr/io.h>

static struct
{
    volatile uint8_t frameReady;
    bonus_link_parser_t parser;   // Filled by the ISR
    bonus_link_frame_t received;  // Copy exposed to the rest of the code
    uint8_t hasReceived;
} bonusApi;

void bonus_api_init(void)
{
    bonus_link_init();
}

/* Bonus console text to the PC, as a line "BONUS:<text>\r\n" like the
 * main's own "DEBUG:" / "ERROR:" lines: the PC tells who speaks. The bonus
 * sends one line per frame (link_log_ln ends it with \r\n). */
static void forward_to_pc(const bonus_link_frame_t *frame)
{
    uart_printstr("BONUS:");
    for (uint8_t i = 0; i < frame->len; i++)
    {
        uart_tx(frame->payload[i]);
    }
}

// Link frames are handled here, the others are exposed (to media).
// ACK once the parser frame is used: the bonus can send the next one
void bonus_api_tick(void)
{
    if (bonusApi.frameReady == 0)
    {
        return;
    }

    switch (bonusApi.parser.frame.type)
    {
    case BONUS_FRAME_FORWARD:
        forward_to_pc(&bonusApi.parser.frame);
        break;
    default: // MUSIC_STATE, SD_CARD_INSERTED / REMOVED
        bonusApi.received = bonusApi.parser.frame;
        bonusApi.hasReceived = 1;
        break;
    }
    bonusApi.frameReady = 0;
    bonus_link_send_ack();
}

uint8_t bonus_api_has_received(void)
{
    return bonusApi.hasReceived;
}

const bonus_link_frame_t *bonus_api_get_received(void)
{
    return &bonusApi.received;
}

void bonus_api_clear_received(void)
{
    bonusApi.hasReceived = 0;
}


// Commands: not ACKed, the bonus answers with a MUSIC_STATE

void bonus_api_send_play(void)
{
    bonus_link_send(MAIN_FRAME_PLAY, 0, 0);
}

void bonus_api_send_pause(void)
{
    bonus_link_send(MAIN_FRAME_PAUSE, 0, 0);
}

void bonus_api_send_next(void)
{
    bonus_link_send(MAIN_FRAME_NEXT, 0, 0);
}

void bonus_api_send_previous(void)
{
    bonus_link_send(MAIN_FRAME_PREV, 0, 0);
}

void bonus_api_send_volume(uint8_t volume)
{
    bonus_link_send(MAIN_FRAME_VOLUME, &volume, sizeof(volume));
}


// Same as the LD2450: parse in the ISR, bytes dropped while a frame waits
// for bonus_api_tick() (the bonus waits for the ACK, nothing should come)
void __attribute__((__signal__, __used__)) USART1_RX_vect(void)
{
    uint8_t data = UDR1; // Read to desactivate the interrupt
    if (bonusApi.frameReady)
    {
        return;
    }

    if (bonus_link_parse_byte(&bonusApi.parser, data))
    {
        bonusApi.frameReady = 1;
    }
}

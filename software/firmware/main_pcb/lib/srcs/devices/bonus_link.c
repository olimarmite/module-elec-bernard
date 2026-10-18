#include "bonus_link.h"

#include "uart.h"
#include <avr/io.h>

_Static_assert(sizeof(bonus_music_state_t) <= BONUS_LINK_MAX_PAYLOAD,
               "bonus_music_state_t bigger than BONUS_LINK_MAX_PAYLOAD");

static void uart1_init(unsigned int ubrr) {
  UBRR1H = (unsigned char)(ubrr >> 8);
  UBRR1L = (unsigned char)ubrr;

  // RX interrupt: the parser runs in it (bonus_api.c)
  UCSR1B = (1 << RXEN1) | (1 << TXEN1) | (1 << RXCIE1);

  /* Set frame format: 8data, 1stop bit */
  UCSR1C = (0 << USBS1) | (1 << UCSZ10) | (1 << UCSZ11);
}

static void uart1_tx(uint8_t data) {
  while (!(UCSR1A & (1 << UDRE1)))
    ;
  UDR1 = data;
}

void bonus_link_init(void)
{
    uart1_init(MYUBRR);
}


enum {
    STEP_SOF,
    STEP_TYPE,
    STEP_LEN,
    STEP_PAYLOAD,
};

// Return 1 when parser->frame holds a complete frame
uint8_t bonus_link_parse_byte(bonus_link_parser_t *parser, uint8_t data)
{
    switch (parser->step)
    {
    case STEP_SOF:
        if (data == BONUS_LINK_SOF)
        {
            parser->step = STEP_TYPE;
        }
        return 0;

    case STEP_TYPE:
        parser->frame.type = data;
        parser->step = STEP_LEN;
        return 0;

    case STEP_LEN:
        if (data > BONUS_LINK_MAX_PAYLOAD)
        {
            parser->step = STEP_SOF;
            return 0;
        }
        parser->frame.len = data;
        parser->cursor = 0;
        if (data == 0)
        {
            parser->step = STEP_SOF;
            return 1;
        }
        parser->step = STEP_PAYLOAD;
        return 0;

    case STEP_PAYLOAD:
        parser->frame.payload[parser->cursor] = data;
        parser->cursor++;
        if (parser->cursor == parser->frame.len)
        {
            parser->step = STEP_SOF;
            return 1;
        }
        return 0;
    }
    parser->step = STEP_SOF;
    return 0;
}


// Blocking, from the main loop only
void bonus_link_send(main_frame_type_t type, const void *payload, uint8_t len)
{
    const uint8_t *bytes = payload;

    uart1_tx(BONUS_LINK_SOF);
    uart1_tx(type);
    uart1_tx(len);
    for (uint8_t i = 0; i < len; i++)
    {
        uart1_tx(bytes[i]);
    }
}

void bonus_link_send_ack(void)
{
    uart1_tx(BONUS_LINK_ACK);
}

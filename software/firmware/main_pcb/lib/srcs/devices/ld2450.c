#include "ld2450.h"

#include "utils.h"
#include <avr/io.h>

#define LD2450_BAUD 250000
#define U2BRR (F_CPU / 16 / LD2450_BAUD - 1)


static void uart2_init(unsigned int ubrr) {
  /*Set baud rate */
  UBRR2H = (unsigned char)(ubrr >> 8);
  UBRR2L = (unsigned char)ubrr;

  // Enable receiver and transmitter */
  UCSR2B = (1 << RXEN2) | (1 << TXEN2) | (1 << RXCIE2);

  // Table 20-11. UCSZn Bits Settings
  /* Set frame format: 8data, 1stop bit (USBS0) */
  UCSR2C = (0 << USBS2) | (1 << UCSZ20) | (1 << UCSZ21);
}

// static inline void uart2_tx(char c) {
//   /* Wait for empty transmit buffer */
//   while (!(UCSR2A & (1 << UDRE2)))
//     ;
//   /* Put data into buffer, sends the data */
//   UDR2 = c;
// }

void ld2450_init()
{
    uart2_init(U2BRR);
}


static const uint8_t frame_header[] = {0xAA, 0xFF, 0x03, 0x00};
static const uint8_t frame_footer[] = {0x55, 0xCC};

#define LD2450_DATA_END (sizeof(frame_header) + sizeof(ld2450_frame_t))

uint8_t ld2450_parse_byte(ld2450_state_t *ld2450State, uint8_t data)
{
    if (ld2450State->cursor < sizeof(frame_header))
    {
        if (data == frame_header[ld2450State->cursor])
        {
            ld2450State->cursor++;
        }
        else
        {
          ld2450State->cursor = (data == frame_header[0]);
        }
        return 0;
    }
    
    if (ld2450State->cursor < LD2450_DATA_END)
    {
        ld2450State->frameBytes[ld2450State->cursor - sizeof(frame_header)] = data;
        ld2450State->cursor++;
        return 0;
    }

    if (data != frame_footer[ld2450State->cursor - LD2450_DATA_END])
    {
        ld2450State->cursor = (data == frame_header[0]);
        return 0;
    }
    if (ld2450State->cursor == LD2450_DATA_END)
    {
        ld2450State->cursor++;
        return 0;
    }
    ld2450State->cursor = 0;
    return 1;
}

static int16_t decode(uint16_t raw)
{
  if (raw & 0x8000)
  {
    return (int16_t)(raw & 0x7FFF);
  }
  return -(int16_t)raw;
}


// 1 bit do signe puis stocké en uint derriere
static void decode_target(ld2450_target_t const *raw, ld2450_target_t *converted)
{
    converted->xDistance = decode((uint16_t)raw->xDistance);
    converted->yDistance = decode((uint16_t)raw->yDistance);
    converted->speed = decode((uint16_t)raw->speed);
    converted->distanceResolution = raw->distanceResolution;
}

void ld2450_decode_frame(ld2450_frame_t const *raw, ld2450_frame_t *converted)
{
  decode_target(&raw->target1, &converted->target1);
  decode_target(&raw->target2, &converted->target2);
  decode_target(&raw->target3, &converted->target3);
}

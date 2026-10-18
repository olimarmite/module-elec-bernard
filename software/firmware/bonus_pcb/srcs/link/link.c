#include "link.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#define SOF 0xA5
#define ACK 0x06

#define FRAME_MUSIC_STATE 0x03
#define FRAME_VOLUME      0x86

#define STRING_SIZE 64
#define STATE_SIZE  (5 + 2 * STRING_SIZE) // status, position, duration, title, artist
#define FRAME_SIZE  (3 + STATE_SIZE)      // SOF, type, len, payload
#define RX_SIZE     64 // power of 2

/* RX: the ISR only stores the bytes. The main loop can block a few ms (SD
 * track change): the UART alone holds 2 bytes. */
static volatile uint8_t rx_ring[RX_SIZE];
static volatile uint8_t rx_head;
static uint8_t rx_tail;

ISR(USART0_RX_vect) {
  uint8_t b = UDR0;
  uint8_t next = (uint8_t)((rx_head + 1) & (RX_SIZE - 1));
  if (next != rx_tail) {
    rx_ring[rx_head] = b;
    rx_head = next;
  }
}

// TX: one frame at a time, until the main ACKs it
static uint8_t tx_buf[FRAME_SIZE];
static uint8_t tx_len;   // 0 = nothing to send
static uint8_t tx_sent;  // bytes written to the UART
static uint8_t tx_moved; // started since the last link_tick()

// Frames from the main: SOF type len payload
enum { RX_SOF, RX_TYPE, RX_LEN, RX_PAYLOAD };
static uint8_t rx_step;
static uint8_t rx_type;
static uint8_t rx_len;
static uint8_t rx_cursor;
static uint8_t rx_payload; // only VOLUME has one, one byte
static uint8_t command;
static int16_t volume = -1;

void link_init(void) {
  UBRR0H = 0;
  UBRR0L = (uint8_t)(F_CPU / 16 / LINK_BAUD - 1); // 3: exact at 16 MHz
  UCSR0A = 0;
  UCSR0B = _BV(RXEN0) | _BV(TXEN0) | _BV(RXCIE0);
  UCSR0C = _BV(UCSZ01) | _BV(UCSZ00); // 8N1
}

static void frame_done(void) {
  if (rx_type == FRAME_VOLUME) {
    if (rx_len == 1) {
      volume = rx_payload;
    }
  } else if (rx_type >= LINK_PLAY && rx_type <= LINK_PREV) {
    command = rx_type;
  }
}

// Outside a frame the main only sends ACKs
static void rx_byte(uint8_t b) {
  switch (rx_step) {
  case RX_SOF:
    if (b == ACK && tx_len && tx_sent == tx_len) {
      tx_len = 0; // the main took our frame
    } else if (b == SOF) {
      rx_step = RX_TYPE;
    }
    break;
  case RX_TYPE:
    rx_type = b;
    rx_step = RX_LEN;
    break;
  case RX_LEN:
    rx_len = b;
    rx_cursor = 0;
    if (b == 0) {
      frame_done();
      rx_step = RX_SOF;
    } else {
      rx_step = RX_PAYLOAD;
    }
    break;
  case RX_PAYLOAD:
    if (rx_cursor == 0) {
      rx_payload = b;
    }
    rx_cursor++;
    if (rx_cursor == rx_len) {
      frame_done();
      rx_step = RX_SOF;
    }
    break;
  }
}

void link_service(void) {
  while (rx_tail != rx_head) {
    rx_byte(rx_ring[rx_tail]);
    rx_tail = (uint8_t)((rx_tail + 1) & (RX_SIZE - 1));
  }
  if (tx_sent < tx_len && (UCSR0A & _BV(UDRE0))) {
    UDR0 = tx_buf[tx_sent++];
  }
}

/* No ACK for a second: the main is busy or gone. Give up, the next update
 * carries the full state. */
void link_tick(void) {
  if (tx_len && !tx_moved) {
    tx_len = 0;
  }
  tx_moved = 0;
}

uint8_t link_busy(void) {
  return tx_len != 0;
}

static void put_string(uint8_t *dst, const char *s) {
  uint8_t i = 0;
  for (; s && s[i] && i < STRING_SIZE - 1; i++) {
    dst[i] = (uint8_t)s[i];
  }
  for (; i < STRING_SIZE; i++) {
    dst[i] = 0;
  }
}

void link_send_media(uint8_t status, const char *title, const char *artist, uint16_t position, uint16_t duration) {
  if (link_busy()) {
    return;
  }
  uint8_t *p = tx_buf;
  *p++ = SOF;
  *p++ = FRAME_MUSIC_STATE;
  *p++ = STATE_SIZE;
  *p++ = status;
  *p++ = (uint8_t)position;
  *p++ = (uint8_t)(position >> 8);
  *p++ = (uint8_t)duration;
  *p++ = (uint8_t)(duration >> 8);
  put_string(p, title);
  p += STRING_SIZE;
  put_string(p, artist);
  tx_sent = 0;
  tx_moved = 1;
  tx_len = FRAME_SIZE;
}

uint8_t link_take_command(void) {
  uint8_t c = command;
  command = 0;
  return c;
}

int16_t link_take_volume(void) {
  int16_t v = volume;
  volume = -1;
  return v;
}

#include "link.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#define STX 0x02
#define ETX 0x03
#define ACK 0x06

#define STRING_SIZE 64
#define UPDATE_SIZE (1 + 2 * STRING_SIZE + 5) // 'm' + api_media_update_t
#define ACK_WINDOW  2
#define RX_SIZE     64 // power of 2

/* RX: the ISR only stores the bytes. The main loop can block a few ms (SD
 * track change) while the main sends ACKs: the UART alone holds 2 bytes. */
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

// TX: one update at a time
static uint8_t tx_buf[UPDATE_SIZE];
static uint8_t tx_len;   // 0 = nothing to send
static uint8_t tx_sent;  // bytes written to the UART
static uint8_t tx_acked; // ACKs received
static uint8_t tx_moved; // started or ACKed since the last link_tick()

// Commands from the main: STX <type> [volume] ETX
static uint8_t rx_pos;   // 0 = waiting for STX
static uint8_t rx_frame[3];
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
  uint8_t type = rx_frame[1];
  if (type == 'v' && rx_pos == 3) {
    volume = rx_frame[2];
  } else if ((type == 'p' || type == 'n' || type == 'b') && rx_pos == 2) {
    command = type;
  }
}

// Outside a frame the main sends ACKs and its debug text (ignored)
static void rx_byte(uint8_t b) {
  if (rx_pos == 0) {
    if (b == ACK && tx_acked < tx_sent) {
      tx_acked++;
      tx_moved = 1;
    } else if (b == STX) {
      rx_frame[rx_pos++] = b;
    }
    return;
  }
  if (b == ETX && rx_pos >= 2) { // the volume byte may be 0x03: only after it
    if (rx_frame[1] != 'v' || rx_pos == 3) {
      frame_done();
      rx_pos = 0;
      return;
    }
  }
  if (rx_pos < sizeof(rx_frame)) {
    rx_frame[rx_pos++] = b;
  } else {
    rx_pos = 0; // not a frame
  }
}

void link_service(void) {
  while (rx_tail != rx_head) {
    rx_byte(rx_ring[rx_tail]);
    rx_tail = (uint8_t)((rx_tail + 1) & (RX_SIZE - 1));
  }
  if (tx_len && tx_acked == tx_len) {
    tx_len = 0; // the main read all of it
  }
  if (tx_sent < tx_len && tx_sent - tx_acked < ACK_WINDOW && (UCSR0A & _BV(UDRE0))) {
    UDR0 = tx_buf[tx_sent++];
  }
}

/* No ACK for a second: the main is busy or gone, and it drops a half-read
 * update after 500 ms. Give up: the next update starts again with 'm'. */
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
  *p++ = 'm';
  put_string(p, title);
  p += STRING_SIZE;
  put_string(p, artist);
  p += STRING_SIZE;
  *p++ = status;
  *p++ = (uint8_t)position;
  *p++ = (uint8_t)(position >> 8);
  *p++ = (uint8_t)duration;
  *p++ = (uint8_t)(duration >> 8);
  tx_sent = 0;
  tx_acked = 0;
  tx_moved = 1;
  tx_len = UPDATE_SIZE;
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

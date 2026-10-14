#include "stream.h"

#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/pgmspace.h>

#include "uart.h"

#if STREAM_ULAW
#define SAMPLE_BYTES 1
/* G.711 mu-law to linear (+-32124), generated from the ITU formula */
static const int16_t ulaw_table[256] PROGMEM = {
  -32124, -31100, -30076, -29052, -28028, -27004, -25980, -24956,
  -23932, -22908, -21884, -20860, -19836, -18812, -17788, -16764,
  -15996, -15484, -14972, -14460, -13948, -13436, -12924, -12412,
  -11900, -11388, -10876, -10364, -9852, -9340, -8828, -8316,
  -7932, -7676, -7420, -7164, -6908, -6652, -6396, -6140,
  -5884, -5628, -5372, -5116, -4860, -4604, -4348, -4092,
  -3900, -3772, -3644, -3516, -3388, -3260, -3132, -3004,
  -2876, -2748, -2620, -2492, -2364, -2236, -2108, -1980,
  -1884, -1820, -1756, -1692, -1628, -1564, -1500, -1436,
  -1372, -1308, -1244, -1180, -1116, -1052, -988, -924,
  -876, -844, -812, -780, -748, -716, -684, -652,
  -620, -588, -556, -524, -492, -460, -428, -396,
  -372, -356, -340, -324, -308, -292, -276, -260,
  -244, -228, -212, -196, -180, -164, -148, -132,
  -120, -112, -104, -96, -88, -80, -72, -64,
  -56, -48, -40, -32, -24, -16, -8, 0,
  32124, 31100, 30076, 29052, 28028, 27004, 25980, 24956,
  23932, 22908, 21884, 20860, 19836, 18812, 17788, 16764,
  15996, 15484, 14972, 14460, 13948, 13436, 12924, 12412,
  11900, 11388, 10876, 10364, 9852, 9340, 8828, 8316,
  7932, 7676, 7420, 7164, 6908, 6652, 6396, 6140,
  5884, 5628, 5372, 5116, 4860, 4604, 4348, 4092,
  3900, 3772, 3644, 3516, 3388, 3260, 3132, 3004,
  2876, 2748, 2620, 2492, 2364, 2236, 2108, 1980,
  1884, 1820, 1756, 1692, 1628, 1564, 1500, 1436,
  1372, 1308, 1244, 1180, 1116, 1052, 988, 924,
  876, 844, 812, 780, 748, 716, 684, 652,
  620, 588, 556, 524, 492, 460, 428, 396,
  372, 356, 340, 324, 308, 292, 276, 260,
  244, 228, 212, 196, 180, 164, 148, 132,
  120, 112, 104, 96, 88, 80, 72, 64,
  56, 48, 40, 32, 24, 16, 8, 0,
};
#else
#define SAMPLE_BYTES 2
#endif

#define PREBUFFER     (STREAM_BUF_SIZE / 2) // start playing half full (~49ms)
#define FLOW_EVERY    512                   // flow message every 512 bytes consumed
#define FREE_MARGIN   16                    // keep a few bytes free (wrap test, in-flight)

/* Byte ring filled by the USART0 RX ISR. Page aligned and a multiple of
 * 256, so the ISR wraps with one compare on the high address byte.
 *   stream_head: next write address (ISR only)
 *   tail:        next read address (main loop only) */
uint8_t stream_buf[STREAM_BUF_SIZE] __attribute__((aligned(256)));
uint8_t *volatile stream_head = stream_buf;

static uint8_t *tail = stream_buf;
static uint8_t *seen_head = stream_buf; // head at the last service, to count received bytes
static uint16_t avail;                  // bytes known readable from tail (cache, main only)
static uint32_t received;               // total bytes received
static uint16_t consumed_since_flow;
static uint8_t playing;
static uint8_t starved;
static uint8_t escape_pending;
static int16_t volume_request = -1; // raw DIG_VOL asked by the PC, -1 = none

/* One byte every 160 cycles at 1Mbaud (320 at 500k). ~45 cycles with entry/exit.
 * No overflow check: the flow control keeps the PC behind the tail. */
ISR(USART0_RX_vect, ISR_NAKED) {
  __asm__ __volatile__(
    "push r30                       \n\t"
    "push r31                       \n\t"
    "push r0                        \n\t"
    "in   r0, __SREG__              \n\t"
    "push r0                        \n\t"
    "lds  r0, %[udr]                \n\t"
    "lds  r30, %[head]              \n\t"
    "lds  r31, %[head]+1            \n\t"
    "st   Z+, r0                    \n\t"
    "cpi  r31, hi8(%[buf]+%[size])  \n\t" // past the end? (end is page aligned)
    "brne 1f                        \n\t"
    "ldi  r31, hi8(%[buf])          \n\t" // r30 is already 0
    "1:                             \n\t"
    "sts  %[head], r30              \n\t"
    "sts  %[head]+1, r31            \n\t"
    "pop  r0                        \n\t"
    "out  __SREG__, r0              \n\t"
    "pop  r0                        \n\t"
    "pop  r31                       \n\t"
    "pop  r30                       \n\t"
    "reti                           \n\t"
    :
    : [udr] "n"(_SFR_MEM_ADDR(UDR0)),
      [head] "i"(&stream_head),
      [buf] "i"(stream_buf),
      [size] "n"(STREAM_BUF_SIZE));
}

static uint8_t *read_head(void) {
  uint8_t sreg = SREG;
  cli();
  uint8_t *head = stream_head;
  SREG = sreg;
  return head;
}

static uint16_t ring_distance(const uint8_t *from, const uint8_t *to) {
  return (uint16_t)(to - from + (to < from ? STREAM_BUF_SIZE : 0));
}

uint16_t stream_fill(void) {
  return ring_distance(tail, read_head());
}

uint8_t stream_playing(void) {
  return playing;
}

// Last volume command since the previous call, -1 if none
int16_t stream_take_volume(void) {
  int16_t v = volume_request;
  volume_request = -1;
  return v;
}

uint8_t stream_take_starved(void) {
  uint8_t s = starved;
  starved = 0;
  return s;
}

// Whole message or nothing: a cut message would desync the PC parser
static void send_flow(void) {
  if (uart_queue_space() < 7) {
    return; // retried at the next service
  }
  uint16_t fill = stream_fill();
  uint16_t free_bytes = STREAM_BUF_SIZE - FREE_MARGIN > fill ? STREAM_BUF_SIZE - FREE_MARGIN - fill : 0;

  uart_queue_byte(STREAM_FLOW_TAG);
  uart_queue_byte((uint8_t)free_bytes);
  uart_queue_byte((uint8_t)(free_bytes >> 8));
  uart_queue_byte((uint8_t)received);
  uart_queue_byte((uint8_t)(received >> 8));
  uart_queue_byte((uint8_t)(received >> 16));
  uart_queue_byte((uint8_t)(received >> 24));
  consumed_since_flow = 0;
}

void stream_init(void) {
  UCSR0B |= _BV(RXEN0) | _BV(RXCIE0);
  send_flow(); // first permission, repeated by stream_tick()
}

// Main loop, often: count received bytes, start playing, send flow
void stream_service(void) {
  uint8_t *head = read_head();

  received += ring_distance(seen_head, head);
  seen_head = head;
  if (!playing && ring_distance(tail, head) >= PREBUFFER) {
    playing = 1;
  }
  if (consumed_since_flow >= FLOW_EVERY) {
    send_flow();
  }
}

// Once per second: keep-alive flow message, play a short tail end
void stream_tick(void) {
  if (!playing && stream_fill() >= SAMPLE_BYTES) {
    playing = 1;
  }
  send_flow();
}

static uint8_t read_byte(void) {
  uint8_t b = *tail++;
  if (tail == stream_buf + STREAM_BUF_SIZE) {
    tail = stream_buf;
  }
  return b;
}

static uint8_t refill(uint8_t need) {
  if (avail < need) {
    avail = stream_fill();
    if (avail < need) {
      playing = 0; // wait for a new prebuffer
      starved = 1;
      return 0;
    }
  }
  return 1;
}

// Next sample, or 0 when not playing (prebuffering) or starved
uint8_t stream_next(int16_t *sample) {
  if (!playing) {
    return 0;
  }
#if STREAM_ULAW
  for (;;) {
    if (!refill(1)) {
      return 0;
    }
    uint8_t b = read_byte();
    avail--;
    consumed_since_flow++;
    if (escape_pending) { // 0x7F, v: command, not audio
      escape_pending = 0;
      volume_request = b;
      continue;
    }
    if (b == STREAM_ESCAPE) {
      escape_pending = 1;
      continue;
    }
    *sample = (int16_t)pgm_read_word(&ulaw_table[b]);
    return 1;
  }
#else
  if (!refill(2)) {
    return 0;
  }
  uint8_t lo = read_byte();
  *sample = (int16_t)(((uint16_t)read_byte() << 8) | lo);
  avail -= 2;
  consumed_since_flow += 2;
  return 1;
#endif
}

uint32_t stream_received(void) {
  return received;
}

int16_t stream_pop_byte(void) {
  if (stream_fill() == 0) {
    return -1;
  }
  avail = 0; // cache no longer valid
  consumed_since_flow++;
  return read_byte();
}

void stream_rearm(void) {
  playing = 0;
  escape_pending = 0;
}

void stream_discard(void) {
  tail = read_head();
  avail = 0;
  playing = 0;
  escape_pending = 0;
  send_flow(); // the PC may send a full buffer again
}

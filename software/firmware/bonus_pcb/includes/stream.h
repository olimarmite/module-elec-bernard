#ifndef STREAM_H
#define STREAM_H

#include <stdint.h>

/* Audio streamed from the PC over USART0 RX, mono at the I2S rate:
 *   STREAM_ULAW 1: G.711 mu-law, 1 byte/sample, 41.7kB/s (500kbaud is enough)
 *   STREAM_ULAW 0: raw s16le, 2 bytes/sample, 83.3kB/s (needs 1Mbaud)
 * The CP2102 adapter cannot do 1Mbaud (driver rounds it), 500k is clean.
 * The board paces the PC with flow messages on TX (shared with the
 * console text):
 *   0x02, free_lo, free_hi, recv0, recv1, recv2, recv3
 * free = bytes the PC may still send, recv = total bytes received so
 * far. The PC sends while (its bytes sent - recv) < free, so a lost or
 * late message only slows it down, never overflows the buffer.
 *
 * Commands from the PC (mu-law only), inline with the audio:
 *   0x7F, v   set the TAS digital volume to raw v (0x30 = 0dB, 0.5dB/step,
 *             0xFF = mute), clamped to the speaker cap by the driver.
 * 0x7F is mu-law "-0": the PC sends silence as 0xFF ("+0") only, so the
 * escape costs nothing. Applied when the bytes are played (after the
 * buffer, ~0.2s), so it stays in sync with the audio. */

#ifndef STREAM_ULAW
#define STREAM_ULAW 1
#endif

#define STREAM_FLOW_TAG 0x02
#define STREAM_ESCAPE   0x7F
#define STREAM_BUF_SIZE 8192 // ~98ms of audio, multiple of 256

void stream_init(void);
void stream_service(void);
void stream_tick(void);
uint8_t stream_next(int16_t *sample);
uint16_t stream_fill(void);
uint8_t stream_playing(void);
uint8_t stream_take_starved(void);
int16_t stream_take_volume(void);
uint32_t stream_received(void);
int16_t stream_pop_byte(void); // one received byte as a console key (not audio), -1 if none
void stream_rearm(void);       // wait for a new prebuffer before playing (keeps the data)
void stream_discard(void);     // drop everything buffered

#endif

#ifndef LINK_H
#define LINK_H

#include <stdint.h>

/* Link to the main board on USART0 (J1 <-> main J10, USART1 there), 250000
 * baud 8N1. Same frames as main_pcb lib/includes/bonus_link.h:
 *
 *   frame: SOF(0xA5) | type | len | payload[len]
 *
 *   bonus -> main  MUSIC_STATE (0x03): status u8, position u16, duration u16
 *                  (seconds, little endian), title[64], artist[64]
 *                  status: 0 = no media, 1 = playing, 2 = paused
 *                  The main ACKs each frame (one 0x06 byte): one frame at a
 *                  time, dropped if no ACK comes within a second
 *   main -> bonus  PLAY 0x82, PAUSE 0x83, NEXT 0x84, PREV 0x85,
 *                  VOLUME 0x86 + u8 (0..255). Not ACKed: the next
 *                  MUSIC_STATE tells the main what happened
 *
 * Nothing else goes out on this UART: no text console in this build. */

#define LINK_BAUD 250000UL

enum { LINK_NO_MEDIA = 0, LINK_PLAYING = 1, LINK_PAUSED = 2 };

// Commands from the main (link_take_command)
enum { LINK_PLAY = 0x82, LINK_PAUSE = 0x83, LINK_NEXT = 0x84, LINK_PREV = 0x85 };

void link_init(void);
void link_service(void);  // main loop: reads the main's bytes, sends the update
void link_tick(void);     // once per second: drops an update the main did not ACK
uint8_t link_busy(void);  // an update is being sent or waits for its ACK
void link_send_media(uint8_t status, const char *title, const char *artist, uint16_t position, uint16_t duration);
uint8_t link_take_command(void); // LINK_PLAY, LINK_PAUSE, LINK_NEXT, LINK_PREV or 0
int16_t link_take_volume(void);  // 0..255, -1 if none came

#endif

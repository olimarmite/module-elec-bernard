#ifndef LINK_H
#define LINK_H

#include <stdint.h>

/* Link to the main board on USART0 (J1 <-> main J10, USART1 there), 250000
 * baud 8N1. The bonus board is a media source for the main, like the PC
 * (main_pcb api_uart.c, pc_companion/media_api.py):
 *
 *   bonus -> main  'm' + api_media_update_t (133 bytes, little endian):
 *                  char title[64]; char artist[64]; uint8_t status;
 *                  uint16_t position; uint16_t duration   (seconds)
 *                  status: 0 = no media, 1 = playing, 2 = paused
 *   main -> bonus  ACK (0x06) for each byte it read: at most 2 bytes are
 *                  sent ahead of the ACKs (the main polls its UART)
 *                  STX 'p' ETX play/pause, STX 'n' ETX next,
 *                  STX 'b' ETX previous,   STX 'v' <0..255> ETX volume
 *
 * Nothing else goes out on this UART (the main would read it as commands):
 * no text console in this build. */

#define LINK_BAUD 250000UL

enum { LINK_NO_MEDIA = 0, LINK_PLAYING = 1, LINK_PAUSED = 2 };

void link_init(void);
void link_service(void);  // main loop: reads the main's bytes, sends the next byte of an update
void link_tick(void);     // once per second: drops an update the main stopped ACKing
uint8_t link_busy(void);  // an update is being sent
void link_send_media(uint8_t status, const char *title, const char *artist, uint16_t position, uint16_t duration);
uint8_t link_take_command(void); // 'p', 'n', 'b' or 0
int16_t link_take_volume(void);  // 0..255, -1 if none came

#endif

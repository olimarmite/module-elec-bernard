#ifndef BOARD_H
#define BOARD_H

#include <avr/io.h>

/* Pin map of the Bernard_Bonus PCB (pcb_design/Bernard_Bonus schematic).
 * The amp side goes through a TXS0108E 5V <-> 3.3V level shifter.
 *
 *   PC0  SCL        TWI (fixed)
 *   PC1  SDA        TWI (fixed)
 *   PC2  PDN        amp power-down, active low (also JTAG TCK)
 *   PC3  ADR/FAULT  amp ADR pin, reused as FAULTZ output after boot (also JTAG TMS)
 *   PD3  TXD1       I2S SDIN  (USART1 MSPIM data, fixed)
 *   PD4  XCK1       I2S SCLK  (USART1 MSPIM clock, fixed)
 *   PD5  OC1A       I2S LRCLK (Timer1 compare output, fixed)
 *   PD0/PD1         USART0 debug console / bootloader
 */

#define TAS_PDN_DDR    DDRC
#define TAS_PDN_PORT   PORTC
#define TAS_PDN_BIT    PC2

#define TAS_FAULT_DDR  DDRC
#define TAS_FAULT_PORT PORTC
#define TAS_FAULT_PIN  PINC
#define TAS_FAULT_BIT  PC3

#define I2S_PORT_PIN   PIND
#define I2S_SDIN_BIT   PD3
#define I2S_SCLK_BIT   PD4
#define I2S_LRCLK_BIT  PD5

#define I2C_BDIV 12 // 400kHz SCL @ 16MHz, prescaler 1: ((F_CPU / SCL) - 16) / 2 (72 = 100kHz)

/* Watchdog: the board restarts by itself if the main loop stops for 2 s
 * (a stuck read or bus...). Urboot starts the app at once after it. */
void board_watchdog_start(void);
void board_watchdog_feed(void);

void board_init(void);
uint8_t board_reset_flags(void);
uint8_t board_reset_mcusr(void);
uint8_t board_reset_r2(void);
uint8_t board_extended_fuse(void);

#endif

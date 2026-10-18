#include "board.h"

#include <avr/boot.h>
#include <avr/wdt.h>

/* Reset cause, captured before the C runtime touches anything (.init3):
 *   MCUSR as left by the bootloader, and r2, where Optiboot-style
 *   bootloaders (Urboot included) pass the MCUSR value they cleared.
 * .noinit: not zeroed by the startup code. */
static uint8_t reset_mcusr __attribute__((section(".noinit")));
static uint8_t reset_r2 __attribute__((section(".noinit")));


void board_capture_reset(void) __attribute__((naked, used, section(".init3")));
void board_capture_reset(void) {
  __asm__ __volatile__("sts %0, r2" : : "i"(&reset_r2) : "memory");
  reset_mcusr = MCUSR;
  MCUSR = 0;
  wdt_disable(); // a watchdog reset keeps the watchdog running
}

void board_watchdog_start(void) {
  wdt_enable(WDTO_2S);
}

void board_watchdog_feed(void) {
  wdt_reset();
}

void board_init(void) {
  // PC2-PC5 are also the JTAG pins. JTAG is fuse-disabled already, this
  // is a defensive no-op. Timed sequence: JTD must be written twice.
  MCUCR |= _BV(JTD);
  MCUCR |= _BV(JTD);
}

uint8_t board_reset_flags(void) {
  return reset_mcusr | reset_r2; // whichever of the two the bootloader left
}

uint8_t board_reset_mcusr(void) {
  return reset_mcusr;
}

uint8_t board_reset_r2(void) {
  return reset_r2;
}

uint8_t board_extended_fuse(void) {
  return boot_lock_fuse_bits_get(GET_EXTENDED_FUSE_BITS);
}

#include "board.h"

void board_init(void) {
  // PC2-PC5 are also the JTAG pins. JTAG is fuse-disabled already, this
  // is a defensive no-op. Timed sequence: JTD must be written twice.
  MCUCR |= _BV(JTD);
  MCUCR |= _BV(JTD);
}

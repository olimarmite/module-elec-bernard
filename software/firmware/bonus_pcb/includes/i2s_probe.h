#ifndef I2S_PROBE_H
#define I2S_PROBE_H

#include <stdint.h>

/* Software logic analyzer on the MCU side of the I2S pins (PIND sampled
 * every 3 CPU cycles). Used to align LRCLK on the MSB of the left slot,
 * and to show the waveform on the console when there is no scope. */

#define I2S_PROBE_SAMPLES 32
#define I2S_PROBE_ERROR_NO_DATA  0x7FFF // SDIN never rose: USART not running
#define I2S_PROBE_TOLERANCE 2           // cycles, the chip tolerates ~ +-I2S_BIT_CYCLES / 2

int16_t i2s_probe_measure(void);
int16_t i2s_probe_calibrate(void);
void i2s_probe_print(void);

#endif

/*
 * main.c - TAS5805M bring-up test for ATmega1284P.
 *
 * What this does, in order:
 *   1. Bring up the debug console (USART1) so you can see what's
 *      happening on a serial monitor (see config.h for baud).
 *   2. Release PDN and initialise the I2C bus, then run a full 7-bit
 *      address bus scan and print what answered. This alone tells you
 *      whether SDA/SCL/GND/PDN are wired correctly, independent of
 *      anything audio-related.
 *   3. Start the I2S clock (BCLK+WS via USART0) running a generated
 *      test tone, THEN run the TAS5805M register init sequence over
 *      I2C and put it in PLAY state.
 *   4. Loop forever, polling and reporting the fault status registers
 *      once a second.
 *
 * If you hear the test tone: control port + audio port + amp + speaker
 * wiring are all good, and you're ready to move from "known test tone"
 * to "real audio from an SD card".
 *
 * If you don't hear anything, work through README.md's checklist in
 * order (I2C scan result first, then fault registers, then scope the
 * BCLK/WS/SDATA lines).
 */

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <util/delay.h>
#include <stdint.h>

#include "config.h"
#include "twi.h"
#include "uart_debug.h"
#include "i2s_usart.h"
#include "tas5805m.h"
#include "tas5805m_regs.h"
#include "sine_table.h"

#define TEST_TONE_HZ 440UL /* concert A - easy to recognise on a small speaker */

static volatile uint16_t s_phase_acc;
static uint16_t s_phase_step;

/* Called from inside the audio ISR (i2s_usart.c) once per output
 * frame - keep this cheap. Returns the next mono sample, written into
 * both the left and right slot by the I2S driver. */
static int16_t test_tone_next_sample(void)
{
    uint8_t idx = (uint8_t)(s_phase_acc >> 8);
    int16_t s = (int16_t)pgm_read_word(&sine_table[idx]);
    s_phase_acc = (uint16_t)(s_phase_acc + s_phase_step);
    return s;
}

/* --- I2C scan bookkeeping ----------------------------------------- */
static uint8_t s_scan_count;
static uint8_t s_scan_last_addr;
static bool s_scan_found_configured;

static void on_i2c_device_found(uint8_t addr)
{
    s_scan_count++;
    s_scan_last_addr = addr;
    if (addr == TAS5805M_I2C_ADDR) {
        s_scan_found_configured = true;
    }
    uart_debug_puts_P(PSTR("  found device at 0x"));
    uart_debug_hex8(addr);
    uart_debug_puts("\n");
}

static void print_fault_byte(const char *label, uint8_t v)
{
    uart_debug_puts(label);
    uart_debug_puts_P(PSTR(" = 0x"));
    uart_debug_hex8(v);
    uart_debug_puts("\n");
}

int main(void)
{
    uart_debug_init(DEBUG_UART_BAUD);
    uart_debug_puts_P(PSTR("\n\n=== TAS5805M / ATmega1284P bring-up ===\n"));

    /* --- Step 1: I2C bus scan, independent of audio ---------------- */
    tas5805m_gpio_init();
    twi_init(I2C_SCL_HZ);

    uart_debug_puts_P(PSTR("Scanning I2C bus...\n"));
    s_scan_count = 0;
    s_scan_found_configured = false;
    twi_scan(on_i2c_device_found);

    uint8_t addr_to_use = TAS5805M_I2C_ADDR;
    if (s_scan_count == 0) {
        uart_debug_puts_P(PSTR("No I2C devices found at all - check SDA/SCL wiring, "
                                "pull-ups, GND, and that PDN is actually released.\n"));
        uart_debug_puts_P(PSTR("Continuing anyway with the configured address 0x"));
        uart_debug_hex8(addr_to_use);
        uart_debug_puts_P(PSTR(" so you can still scope the I2S lines below.\n"));
    } else if (s_scan_found_configured) {
        uart_debug_puts_P(PSTR("Configured address matches a device on the bus - using it.\n"));
    } else if (s_scan_count == 1) {
        addr_to_use = s_scan_last_addr;
        uart_debug_puts_P(PSTR("Configured address wasn't seen, but exactly one device "
                                "was found - using 0x"));
        uart_debug_hex8(addr_to_use);
        uart_debug_puts_P(PSTR(" instead. Update TAS5805M_I2C_ADDR in config.h to match.\n"));
    } else {
        uart_debug_puts_P(PSTR("Multiple devices found and none matched the configured "
                                "address - set TAS5805M_I2C_ADDR in config.h to the right "
                                "one from the list above.\n"));
    }

    /* --- Step 2: start the I2S clock BEFORE the register sequence -- */
    /* The TAS5805M's internal PLL locks to BCLK; several steps in the
     * init sequence (and the chip's own clock-fault detection) expect
     * a stable, free-running bit clock to already be present. */
    s_phase_acc = 0;
    s_phase_step = (uint16_t)(((uint32_t)TEST_TONE_HZ << 16) / I2S_SAMPLE_RATE_HZ);
    i2s_init(I2S_SAMPLE_RATE_HZ, test_tone_next_sample);
    i2s_start();
    sei(); /* global interrupts on - required for the audio ISR */
    _delay_ms(50);

    uart_debug_puts_P(PSTR("I2S clock running, generating "));
    uart_debug_u16((uint16_t)TEST_TONE_HZ);
    uart_debug_puts_P(PSTR(" Hz test tone at "));
    uart_debug_u16((uint16_t)I2S_SAMPLE_RATE_HZ);
    uart_debug_puts_P(PSTR(" Hz sample rate.\n"));

    /* --- Step 3: register init + PLAY --------------------------------*/
    uart_debug_puts_P(PSTR("Running TAS5805M register init on address 0x"));
    uart_debug_hex8(addr_to_use);
    uart_debug_puts_P(PSTR("...\n"));

    bool init_ok = tas5805m_init(addr_to_use);
    if (init_ok) {
        uart_debug_puts_P(PSTR("Init sequence: all I2C writes ACKed. Chip should be in "
                                "PLAY state now - you should hear the tone.\n"));
    } else {
        uart_debug_puts_P(PSTR("Init sequence: at least one I2C write was NOT ACKed. "
                                "Check the address and wiring. Continuing so you can still "
                                "inspect fault registers below.\n"));
    }

    /* --- Step 4: idle loop, report status once a second ------------- */
    for (;;) {
        _delay_ms(1000);

        tas5805m_fault_t f;
        if (!tas5805m_read_faults(addr_to_use, &f)) {
            uart_debug_puts_P(PSTR("[status] I2C read of fault registers failed.\n"));
            continue;
        }

        if (tas5805m_fault_present(&f)) {
            uart_debug_puts_P(PSTR("[status] FAULT reported:\n"));
            print_fault_byte("  CHAN_FAULT   ", f.chan_fault);
            print_fault_byte("  GLOBAL_FAULT1", f.global_fault1);
            print_fault_byte("  GLOBAL_FAULT2", f.global_fault2);
            print_fault_byte("  OT_WARNING   ", f.ot_warning);
        } else {
            uart_debug_puts_P(PSTR("[status] OK, no faults.\n"));
        }
    }
}

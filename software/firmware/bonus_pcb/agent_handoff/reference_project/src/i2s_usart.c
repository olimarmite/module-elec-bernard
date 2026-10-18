#include "i2s_usart.h"
#include "config.h"

#include <avr/io.h>
#include <avr/interrupt.h>
#include <stddef.h>

/*
 * Frame layout emitted, 4 bytes per stereo frame (16-bit words):
 *   frame_pos 0: L MSB   (WS -> HIGH here, "left" slot begins)
 *   frame_pos 1: L LSB
 *   frame_pos 2: R MSB   (WS -> LOW here, "right" slot begins)
 *   frame_pos 3: R LSB
 *
 * Hardware timing rule this ISR relies on (see i2s_usart.h for the
 * long version): the UDRE interrupt fires at the exact instant the
 * byte we previously queued STARTS shifting out on the wire. So:
 *   - the WS pin, a plain immediate GPIO write, is set *now* for the
 *     byte that is starting *now* (frame_pos) - that's correct in
 *     real time.
 *   - UDR must be loaded *now* with the data for the *next* byte
 *     (frame_pos+1), because the byte for frame_pos itself was
 *     already latched into the shift register one interrupt ago.
 * That means the sample fetch has to happen one byte-time ahead of
 * when its word-select edge occurs, which is why it's done in the
 * frame_pos==3 case below (preparing frame_pos==0 of the *next*
 * frame).
 */

static volatile uint16_t s_cur_sample_bits;
static volatile uint8_t s_frame_pos;
static i2s_sample_source_t s_source;

static inline void ws_set_left(void)  { I2S_WS_PORT |=  (1 << I2S_WS_BIT); }
static inline void ws_set_right(void) { I2S_WS_PORT &= (uint8_t)~(1 << I2S_WS_BIT); }

ISR(USART0_UDRE_vect)
{
    switch (s_frame_pos) {
    case 0: /* L MSB starting now */
        ws_set_left();
        UDR0 = (uint8_t)(s_cur_sample_bits & 0xFF); /* queue L LSB */
        break;
    case 1: /* L LSB starting now */
        UDR0 = (uint8_t)(s_cur_sample_bits >> 8);   /* queue R MSB (mono: same sample) */
        break;
    case 2: /* R MSB starting now */
        ws_set_right();
        UDR0 = (uint8_t)(s_cur_sample_bits & 0xFF); /* queue R LSB */
        break;
    case 3: /* R LSB starting now */
        s_cur_sample_bits = (uint16_t)(s_source ? s_source() : 0);
        UDR0 = (uint8_t)(s_cur_sample_bits >> 8);   /* queue next frame's L MSB */
        break;
    }
    s_frame_pos = (uint8_t)((s_frame_pos + 1) & 0x03);
}

void i2s_init(uint32_t sample_rate_hz, i2s_sample_source_t source)
{
    s_source = source;
    s_frame_pos = 0;
    s_cur_sample_bits = 0;

    /* BCLK = 32 * fs (16 bits x 2 channels, no MCLK needed - the
     * TAS5805M derives its internal clocks from BCLK via PLL). */
    uint32_t bclk_hz = sample_rate_hz * 32UL;
    uint16_t ubrr = (uint16_t)((F_CPU / (2UL * bclk_hz)) - 1UL);

    /* XCK0 (PB0) and TXD0 (PD1) must be outputs for master mode. */
    DDRB |= (1 << PB0);
    DDRD |= (1 << PD1);
    I2S_WS_DDR |= (1 << I2S_WS_BIT);
    ws_set_right(); /* idle low */

    UBRR0H = (uint8_t)(ubrr >> 8);
    UBRR0L = (uint8_t)(ubrr & 0xFF);

    /* Master SPI mode (UMSEL01:0 = 11), SPI mode 0 equivalent:
     * UCPOL0=0 -> data (TXD0) changes on the falling BCLK edge and is
     * stable well before the rising edge, which is when a standard
     * I2S/LJ receiver like the TAS5805M samples it. UCPHA0=0,
     * UDORD0=0 (MSB first). */
    UCSR0C = (1 << UMSEL01) | (1 << UMSEL00);
    UCSR0B = (1 << TXEN0);
}

void i2s_start(void)
{
    /* Note: because UDR0/the shift register are both idle at this
     * point, the very first byte written from the ISR goes out
     * immediately instead of one byte-time later as it does once
     * steady state is reached. That shifts framing by one byte for
     * the first frame only (worth at most one silent/glitchy frame
     * at power-up) and then self-corrects permanently - harmless for
     * this bring-up use case. */
    s_frame_pos = 0;
    UCSR0B |= (1 << UDRIE0);
}

void i2s_stop(void)
{
    UCSR0B &= (uint8_t)~(1 << UDRIE0);
}

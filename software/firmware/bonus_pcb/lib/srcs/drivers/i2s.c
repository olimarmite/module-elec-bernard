#include "i2s.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#define I2S_SDIN_PIN PD3  // TXD1
#define I2S_SCLK_PIN PD4  // XCK1
#define I2S_LRCLK_PIN PD5 // OC1A

/* Ring of bytes as they go on the wire: L_hi, L_lo, R_hi, R_lo, ...
 * Aligned on 256: a byte's address is (ring page, index), the 8-bit index
 * wraps by itself, and index % 4 == 0 is always L_hi.
 *   ringRead: next byte the interrupt sends (interrupt only)
 *   ringWrite: next byte the main loop writes, multiple of 4 (main loop only) */
static uint8_t ring[256] __attribute__((aligned(256)));
static volatile uint8_t ringRead;
static volatile uint8_t ringWrite;
static volatile uint8_t underrun; // set non-zero by the interrupt, cleared by i2s_take_underrun()

/* UDRE fires when UDR1 has just moved to the shift register: the byte
 * written now goes out after the one that just started (96 cycles).
 * Asm to stay short: only instructions that leave the flags alone (lds,
 * sts, ld, ldi, cpse, rjmp), so SREG is not saved; only r0, r30, r31 are.
 * ~39 cycles per byte: 4-5 response + 3 jmp + 6 push + 14 body + 6 pop + 5 reti.
 * Ring empty: still goes on, so index % 4 stays in phase with LRCLK; old
 * bytes go out for one turn and the main loop catches up.
 *
 * Same thing in C (~58 cycles: GCC saves SREG, because `+ 1` changes the
 * flags, and RAMPZ, because it uses Z):
 *
 *   ISR(USART1_UDRE_vect)
 *   {
 *       uint8_t i = ringRead;      // lds  r30, ringRead
 *       if (i == ringWrite)        // lds  r31, ringWrite / cpse r30, r31
 *           underrun = 1;          // sts  underrun, r31 (the ring page, never 0)
 *       UDR1 = ring[i];            // ldi  r31, hi8(ring): Z = ring + i, ld r0, Z+
 *       ringRead = i + 1;          // Z+ already did i + 1 in r30: sts ringRead, r30
 *   }
 */
ISR(USART1_UDRE_vect, ISR_NAKED)
{
    __asm__ __volatile__(
        "push r30                 \n\t"
        "push r31                 \n\t"
        "push r0                  \n\t"
        "lds  r30, %[rd]          \n\t" // r30 = ringRead
        "lds  r31, %[wr]          \n\t"
        "cpse r30, r31            \n\t" // ringRead == ringWrite: empty
        "rjmp 1f                  \n\t"
        "ldi  r31, hi8(%[ring])   \n\t"
        "sts  %[ur], r31          \n\t" // underrun = ring page, never 0
        "1:                       \n\t"
        "ldi  r31, hi8(%[ring])   \n\t" // Z = &ring[ringRead]
        "ld   r0, Z+              \n\t" // Z+ leaves SREG alone, r30 = ringRead + 1
        "sts  %[udr], r0          \n\t"
        "sts  %[rd], r30          \n\t"
        "pop  r0                  \n\t"
        "pop  r31                 \n\t"
        "pop  r30                 \n\t"
        "reti                     \n\t"
        :
        : [rd] "i"(&ringRead),
          [wr] "i"(&ringWrite),
          [ur] "i"(&underrun),
          [ring] "i"(ring),
          [udr] "n"(_SFR_MEM_ADDR(UDR1)));
}

void i2s_init(void)
{
    DDRD |= (1 << I2S_SDIN_PIN) | (1 << I2S_SCLK_PIN) | (1 << I2S_LRCLK_PIN);
    PORTD &= ~((1 << I2S_SDIN_PIN) | (1 << I2S_SCLK_PIN) | (1 << I2S_LRCLK_PIN));
    for (uint16_t i = 0; i < sizeof(ring); i++)
    {
        ring[i] = 0; // silence
    }
}

void i2s_start(void)
{
    // Timer1 stopped, CTC (TOP = OCR1A), OC1A toggles on match: LRCLK
    TCCR1B = 0;
    TCCR1A = (1 << COM1A0);
    OCR1A = I2S_HALF_FRAME_CYCLES - 1;
    TCNT1 = 0;
    if (PIND & (1 << I2S_LRCLK_PIN))
    {
        TCCR1C = (1 << FOC1A); // start with LRCLK low
    }

    // Master SPI init order from the datasheet: UBRR 0, XCK output, mode, TX on, then the rate
    UBRR1 = 0;
    UCSR1C = (1 << UMSEL11) | (1 << UMSEL10); // master SPI, MSB first, data changes on falling SCLK
    UCSR1B = (1 << TXEN1);

    // Both clocks start together, interrupts off: always the same phase
    uint8_t sreg = SREG;
    cli();
    ringRead = 1;
    ringWrite = 8; // a few bytes ahead of the interrupt, on a frame boundary
    UBRR1 = I2S_UBRR;               // also restarts the baud generator
    UDR1 = ring[0];                 // empty pipeline: straight to the shift register
    TCCR1B = (1 << WGM12) | (1 << CS10); // LRCLK starts, prescaler 1
    UCSR1B = (1 << TXEN1) | (1 << UDRIE1);
    SREG = sreg;
}

void i2s_stop(void)
{
    UCSR1B = 0; // the bytes already queued go out, then it stops
    TCCR1B = 0;
}

uint8_t i2s_free_frames(void)
{
    return (uint8_t)(ringRead - ringWrite - 1) >> 2;
}

void i2s_write_frame(int16_t left, int16_t right)
{
    uint8_t i = ringWrite;

    ring[i] = (uint8_t)((uint16_t)left >> 8);
    ring[(uint8_t)(i + 1)] = (uint8_t)left;
    ring[(uint8_t)(i + 2)] = (uint8_t)((uint16_t)right >> 8);
    ring[(uint8_t)(i + 3)] = (uint8_t)right;
    ringWrite = i + 4; // published after the data (one byte store: atomic)
}

uint8_t i2s_take_underrun(void)
{
    uint8_t flag = underrun;

    underrun = 0;
    return flag != 0;
}

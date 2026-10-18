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
    TCNT1 = I2S_LRCLK_OFFSET; // LRCLK edges that many cycles earlier (see i2s.h)
    if (PIND & (1 << I2S_LRCLK_PIN))
    {
        TCCR1C = (1 << FOC1A); // start with LRCLK low
    }

    // Master SPI init order from the datasheet: UBRR 0, XCK output, mode, TX on, then the rate
    UBRR1 = 0;
    UCSR1C = (1 << UMSEL11) | (1 << UMSEL10); // master SPI, MSB first, data changes on falling SCLK
    UCSR1B = (1 << TXEN1);

    uint8_t sreg = SREG;
    cli();
    ringRead = 1;
    ringWrite = 8; // a few bytes ahead of the interrupt, on a frame boundary

    /* Both clocks started by 3 stores in a row, interrupts off: always the
     * same number of cycles between them, whatever the compiler does, so
     * I2S_LRCLK_OFFSET stays right. Changing these 3 lines means measuring
     * again (I2S_PROBE). */
    __asm__ __volatile__(
        "sts %[ubrrl], %[rate]  \n\t" // baud generator restarts at the rate
        "sts %[udr], %[first]   \n\t" // empty pipeline: straight to the shift register
        "sts %[tccr], %[timer]  \n\t" // Timer1 runs: LRCLK
        :
        : [ubrrl] "n"(_SFR_MEM_ADDR(UBRR1L)),
          [udr] "n"(_SFR_MEM_ADDR(UDR1)),
          [tccr] "n"(_SFR_MEM_ADDR(TCCR1B)),
          [rate] "r"((uint8_t)I2S_UBRR),
          [first] "r"(ring[0]),
          [timer] "r"((uint8_t)((1 << WGM12) | (1 << CS10)))); // CTC, prescaler 1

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


#ifdef I2S_PROBE

#define PROBE_SAMPLES 48 // 144 cycles: within the USART margin (UDR1 + shift register)
#define PROBE_SAMPLE_CYCLES 3 // in + st

static uint8_t probeSamples[PROBE_SAMPLES];

static uint8_t probe_level(uint8_t i, uint8_t pin)
{
    return (probeSamples[i] >> pin) & 1;
}

int16_t i2s_probe_measure(void)
{
    // Left = 0x8000, right = 0: SDIN rises once per frame, on the left MSB
    for (uint16_t i = 0; i < sizeof(ring); i++)
    {
        ring[i] = (i % 4 == 0) ? 0x80 : 0x00;
    }

    // The interrupt has just put L_hi (index % 4 == 0) in UDR1: the frame
    // starts ~50 cycles after the capture does
    while ((ringRead & 3) == 1)
    {
    }
    while ((ringRead & 3) != 1)
    {
    }

    uint8_t *sample = probeSamples;
    uint8_t sreg = SREG;
    cli();
    __asm__ __volatile__(
        ".rept %[n]                 \n\t"
        "in   __tmp_reg__, %[pin]   \n\t" // 1 cycle
        "st   X+, __tmp_reg__       \n\t" // 2 cycles
        ".endr                      \n\t"
        : "+x"(sample)
        : [pin] "I"(_SFR_IO_ADDR(PIND)),
          [n] "n"(PROBE_SAMPLES)
        : "memory");
    SREG = sreg;

    int8_t rise = -1;
    for (uint8_t i = 1; i < PROBE_SAMPLES && rise < 0; i++)
    {
        if (!probe_level(i - 1, I2S_SDIN_PIN) && probe_level(i, I2S_SDIN_PIN))
        {
            rise = i;
        }
    }
    if (rise < 0)
    {
        return I2S_PROBE_NOT_FOUND;
    }

    // The LRCLK edge (either way) closest to the MSB
    int8_t best = -1;
    for (uint8_t i = 1; i < PROBE_SAMPLES; i++)
    {
        if (probe_level(i - 1, I2S_LRCLK_PIN) != probe_level(i, I2S_LRCLK_PIN))
        {
            int8_t distance = i - rise;
            int8_t bestDistance = best - rise;
            if (best < 0 || (distance < 0 ? -distance : distance) < (bestDistance < 0 ? -bestDistance : bestDistance))
            {
                best = i;
            }
        }
    }
    if (best < 0)
    {
        return I2S_PROBE_NOT_FOUND;
    }
    return (int16_t)(best - rise) * PROBE_SAMPLE_CYCLES;
}

#endif

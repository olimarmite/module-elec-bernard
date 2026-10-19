#include "spi.h"

#include <avr/io.h>

#define SPI_SS_PIN PB4
#define SPI_MOSI_PIN PB5
#define SPI_MISO_PIN PB6
#define SPI_SCK_PIN PB7

#define SPI_WAIT_MAX 4000 // ~1.5 ms: a byte takes 2 us at 8 MHz, 64 us at 125 kHz

void spi_init_slow(void)
{
    DDRB |= (1 << SPI_SS_PIN) | (1 << SPI_MOSI_PIN) | (1 << SPI_SCK_PIN);
    DDRB &= ~(1 << SPI_MISO_PIN);
    SPCR = (1 << SPE) | (1 << MSTR) | (1 << SPR1) | (1 << SPR0); // F_CPU / 128
    SPSR = 0;
}

void spi_fast(void)
{
    SPCR = (1 << SPE) | (1 << MSTR); // F_CPU / 4, doubled by SPI2X
    SPSR = (1 << SPI2X);
}

uint8_t spi_transfer(uint8_t out)
{
    SPDR = out;
    for (uint16_t i = 0; !(SPSR & (1 << SPIF)); i++)
    {
        if (i == SPI_WAIT_MAX)
        {
            return 0xFF; // never completed: seen as "no answer", never hangs
        }
    }
    return SPDR;
}

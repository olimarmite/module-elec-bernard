# include "spi.h"

// From the ATmega2560 datasheet

void SPI_master_init(void)
{
    /* Set MOSI and SCK output, all others input */
    DDR_SPI |= _BV(DD_MOSI)|_BV(DD_SCK);
    PORTB |= (1 << DD_SS);
    DDR_SPI |= _BV(DD_SS);

// Master mode
PORTB |= _BV(DD_SS);
DDR_SPI |= _BV(DD_SS);

/* Enable SPI, Master, set clock rate fck/16 */
SPCR = _BV(SPE)|_BV(MSTR)|_BV(SPR0);


}

void SPI_master_transmit(char cData)
{
    /* Start transmission */
    SPDR = cData;
    /* Wait for transmission complete */
    while(!(SPSR & _BV(SPIF)))
    ;
}



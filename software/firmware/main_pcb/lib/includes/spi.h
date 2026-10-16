#ifndef SPI_H
# define SPI_H

#include <avr/io.h>

# define DDR_SPI DDRB
# define DD_MOSI DDB2
# define DD_MISO DDB3
# define DD_SCK DDB1
# define DD_SS DDB0



void SPI_master_init(void);
void SPI_master_transmit(char cData);


#endif
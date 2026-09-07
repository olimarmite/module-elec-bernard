#include <stdint.h>
#include <util/delay.h>
#include <avr/io.h>
#include <stdbool.h>

#define SPI_BAUD_RATE   2000000  // 2Mhz

void mspim_init(void)
{
    // Set baud rate register to 0, according to the init code in the docs
    UBRR3 = 0;
    // Set clock pin direction to output, enables master mode
    // Set tx pin to output too
    DDRJ |= (1 << 2) | (1 << 1);
    // Control/status register C
    // Set USART mode. Mode 11: Master SPI
    UCSR3C = 0b11 << UMSEL30;
    // Control/status register B
    // Enable receiver and transmitter
    // Interupts are disabled
    UCSR3B = (1 << RXEN3) | (1 << TXEN3);
    // According to the formula page 203:
    UBRR3 = F_CPU / (2 * SPI_BAUD_RATE) - 1;
}

uint8_t mspim_transfer(uint8_t data)
{
    /* Wait for empty transmit buffer */
    while (~UCSR3A & (1 << UDRE3));
    /* Put data into buffer, sends the data */
    UDR3 = data;
}

void mspim_disable(void)
{
    UBRR3 = 0;
    // Disable receiver and transmitter
    UCSR3B &= ~(1 << RXEN3) & ~(1 << TXEN3);
}

void mspim_start(void)
{
    mspim_transfer(0x00);
    mspim_transfer(0x00);
    mspim_transfer(0x00);
    mspim_transfer(0x00);
}

void mspim_stop(void)
{
    mspim_transfer(0xFF);
    mspim_transfer(0xFF);
    mspim_transfer(0xFF);
    mspim_transfer(0xFF);

    mspim_transfer(0xFF);
    mspim_transfer(0xFF);
    mspim_transfer(0xFF);
    mspim_transfer(0xFF);

    PORTJ &= ~(1 << 1);
}

void mspim_set_led(uint8_t r, uint8_t g, uint8_t b, uint8_t br)
{
    mspim_transfer(0xE0 | (br & 0x1F));
    mspim_transfer(b);
    mspim_transfer(g);
    mspim_transfer(r);
}

void rgb_init(void)
{
    mspim_init();
    mspim_start();
    for (int i = 0; i < 60; i++) {
        mspim_set_led(0, 0, 0, 0);
    }
    mspim_stop();
}

void rgb_display(void)
{
    static uint8_t color = 0;

    mspim_start();
    for (int i = 0; i < 3; i++) {
        if (color == 0)
            mspim_set_led(0x20, 0, 0, 2); 
        else if (color == 1)
            mspim_set_led(0, 0x20, 0, 2);
        else
            mspim_set_led(0, 0, 0x20, 2);
    } 

    for(int i = 3; i < 60; i++) {
        mspim_set_led(0, 0, 0, 0);
    }
    mspim_stop();

    if (++color >= 3) color = 0;
}

void main(void) {
    DDRJ |= 1  <<  6; // debug LED direction
    rgb_init();

    while (true) {
        PORTJ ^= 1 << 6; // toggle debug LED
        rgb_display();
        _delay_ms(300);
    }
}

#include <util/delay.h>
#include <avr/io.h>

#include "max7219.h"
#include "spi.h"


void MAX7219_transmission_start()
{
    // Set CS low to select the device
    MAX7219_CS_PORT &= ~(1 << MAX7219_CS_PIN);
}

void MAX7219_transmission_send(uint8_t address, uint8_t data)
{
    SPI_master_transmit(address);
    SPI_master_transmit(data);
}

void MAX7219_transmission_stop()
{
    // Set CS high to select the device
    MAX7219_CS_PORT |= (1 << MAX7219_CS_PIN);
}


void MAX7219_broadcast(uint8_t address, uint8_t data)
{
    MAX7219_transmission_start();
    for (uint8_t i = 0; i < MATRIX_COUNT; ++i)
    {
        MAX7219_transmission_send(address, data);
    }
    MAX7219_transmission_stop();
}


// Prefer sending instruction to both matrix at same time if you can
void MAX7219_send_to_matrix_id(uint8_t address, uint8_t data, uint8_t matrixId)
{
    MAX7219_transmission_start();
    for (uint8_t i = 0; i < MATRIX_COUNT; ++i)
    {
        if (i != matrixId)
        {
            MAX7219_transmission_send(0x0, 0x0);
        }
        else {
            MAX7219_transmission_send(address, data);
        }
    }
    MAX7219_transmission_stop();
}

void MAX7219_send_settings()
{
    MAX7219_broadcast(MAX7219_REG_DISPLAY_TEST, 0x0); // Display Test: off
    MAX7219_broadcast(MAX7219_REG_DECODE_MODE, 0x0); // Decode Mode: No decode
    MAX7219_broadcast(MAX7219_REG_SCAN_LIMIT, 0x7); // Scan Limit: Display all lines
    MAX7219_broadcast(MAX7219_REG_SHUTDOWN, 0x1); // Shutdown: Normal operation
}

void MAX7219_init()
{
    // Set CS output, high
    MAX7219_CS_PORT |= _BV(MAX7219_CS_PIN);
    MAX7219_CS_DDR |= _BV(MAX7219_CS_PIN);

    MAX7219_send_settings();
    MAX7219_broadcast(MAX7219_REG_INTENSITY, 0xF);
}


void update_multi_matrix(uint8_t *matrixState, uint8_t matrixCount, uint8_t matrixOffset) {
    for (uint8_t row = 0; row < 8; row++)
    {
        MAX7219_transmission_start();
        for (uint8_t matrix_id = 0; matrix_id < matrixCount; matrix_id++) 
        {
            MAX7219_transmission_send(row + 1, matrixState[row + (matrix_id * matrixOffset)]);
        }
        MAX7219_transmission_stop();
    }
}

void update_all_matrix(uint8_t *matrixState) {
    for (uint8_t i = 0; i < 8; i++) {
        MAX7219_broadcast(i + 1, matrixState[i]);
    }
}

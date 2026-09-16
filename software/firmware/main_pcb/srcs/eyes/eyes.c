#include "uart.h"
#include "max7219.h"
#include "spi.h"

#include <util/delay.h>

uint8_t matrixAnimation[3][2][8] = {
          {
            
                {
                    0b10000001,
                    0b01000010,
                    0b00100100,
                    0b00011000,
                    0b00011000,
                    0b00100100,
                    0b01000010,
                    0b10000001},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
          {
            
                {
                    0b00000000,
                    0b00000000,
                    0b00000000,
                    0b11111111,
                    0b11111111,
                    0b00000000,
                    0b00000000,
                    0b00000000},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
        {
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                  
            }
        };





void eyes_animate()
{

    update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(3000);
        
    update_multi_matrix(matrixAnimation[1][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(140);
    update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(200);
    update_multi_matrix(matrixAnimation[1][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(140);
    update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(1000);
    update_multi_matrix(matrixAnimation[2][0], 2, sizeof(matrixAnimation[0][0]));
    _delay_ms(1500);
}
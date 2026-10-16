#ifndef MAX7219_H
#define MAX7219_H


#include <avr/io.h>

# define MATRIX_COUNT 2

# define MAX7219_CS_DDR DDRE
# define MAX7219_CS_PORT PORTE
# define MAX7219_CS_PIN PE4


# define MAX7219_REG_NO_OP 0x0
# define MAX7219_REG_DIGIT_0 0x1
# define MAX7219_REG_DIGIT_1 0x2
# define MAX7219_REG_DIGIT_2 0x3
# define MAX7219_REG_DIGIT_3 0x4
# define MAX7219_REG_DIGIT_4 0x5
# define MAX7219_REG_DIGIT_5 0x6
# define MAX7219_REG_DIGIT_6 0x7
# define MAX7219_REG_DIGIT_7 0x8
# define MAX7219_REG_DECODE_MODE 0x9
# define MAX7219_REG_INTENSITY 0xA
# define MAX7219_REG_SCAN_LIMIT 0xB
# define MAX7219_REG_SHUTDOWN 0xC
# define MAX7219_REG_DISPLAY_TEST 0xF


void update_multi_matrix(uint8_t *matrixState, uint8_t matrixCount, uint8_t matrixOffset);
void update_all_matrix(uint8_t *matrixState);
void MAX7219_init();
void MAX7219_send_to_matrix_id(uint8_t address, uint8_t data, uint8_t matrixId);
void MAX7219_broadcast(uint8_t address, uint8_t data);

void MAX7219_transmission_start();
void MAX7219_transmission_send(uint8_t address, uint8_t data);
void MAX7219_transmission_stop();


#endif
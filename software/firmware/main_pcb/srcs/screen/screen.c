#include "screen.h"
#include "ssd1322.h"
#include "font.h"

void screen_init(){
    //seting output for D/C, reset and CS2 respectively
    DDRB |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

}

void screen_print_char(const uint8_t ch, uint8_t XOffset, uint8_t YOffset){

    uint8_t realCh = ch - 0x20;
    ssd1322_send_command_data(ColumnAdress, XOffset);
    ssd1322_send_data(XOffset + 1); //8 de large

    ssd1322_send_command_data(RowAdress, YOffset);
    ssd1322_send_data(YOffset + 15);//8 de haut

    const uint8_t *bitmap = font[realCh];

    ssd1322_send_command(WriteRam);

    for(uint8_t row = 0; row < 16; row ++)
    {
        for(uint8_t column = 0; column < 8; column += 2)
        {
            uint8_t pixel = bitmap[row] >> (8 - (column + 2));
            pixel &= 3;

            pixel |= ((pixel & 2)  << 6) | ((pixel & 2)  << 5) | ((pixel & 2)  << 4) | ((pixel & 2)  << 3);
            pixel |= ((pixel & 1)  << 3) | ((pixel & 1)  << 2) | ((pixel & 1)  << 1);
            ssd1322_send_data(pixel);
        }
    }
}

void screen_putstr(const uint8_t *str, uint8_t XOffset, uint8_t YOffset){    
    uint8_t i = 0;
    for (uint8_t i = 0; str[i] && i < columnEnd; i ++){
        screen_print_char(str[i], XOffset, YOffset);
        XOffset +=2;
    }
}



void actualise_screen(){

}
#include "screen.h"
#include "font.h"

void screen_print_char(uint8_t ch, uint8_t XOffset, uint8_t YOffset){

    ssd1322_send_command_data(ColumnAdress, XOffset);
    ssd1322_send_data(XOffset + 1); //8 de large

    ssd1322_send_command_data(RowAdress, YOffset);
    ssd1322_send_data(YOffset + 15);//8 de long

    const uint8_t *bitmap = font[ch];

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


void screen_init(){
    //seting output for D/C, reset and CS2 respectively
    DDRJ |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

}

void ssd1322_reset(){
    //reset screen    
    PORTJ &= ~(1 << ResetScreen);

    //check value needed
    _delay_ms(100);

    //restore normal operation
    PORTJ |= (1 << ResetScreen);
    _delay_ms(100);

}

void ssd1322_send_command(uint8_t command){
    //DC and CS = 0
    PORTJ &= ~((1 << CS2) | (1 << DC));
    
    //send command
    SPI_master_transmit(command);
    
    //set CS to 1;
    PORTJ |= (1 << CS2);
}

void ssd1322_send_data(uint8_t data){
    //CS = 0
    PORTJ &= ~(1 << CS2);
    //D/C = 1
    PORTJ |= (1 << DC);

    //send data
    SPI_master_transmit(data);

    //set CS to 1;
    PORTJ |= (1 << CS2);
}

void ssd1322_send_command_data(uint8_t command, uint8_t data){
    ssd1322_send_command(command);
    ssd1322_send_data(data);
}

static uint8_t pixel_on(uint16_t x, uint8_t y)
{
    return (y < 4 && x < 128) || (x < 4 && y < 32);
}


void ssd1322_init(){

    //reset screen
    ssd1322_reset();

    // unlock command
    ssd1322_send_command_data(CommandLock, unlock);

    //end display
    ssd1322_send_command(DisplayOff);

    //set ssd1322 clock
    ssd1322_send_command_data(DisplayClock, clockValue);

    //set up screen height 
    ssd1322_send_command_data(MuxRatio, displayLine);

    //set display offset
    ssd1322_send_command_data(DisplayOffset, offset);

    //set start line
    ssd1322_send_command_data(DisplayStartLine, startLine);

    //set remap here
    ssd1322_send_command(Remap);
    ssd1322_send_data(0x16);
    ssd1322_send_data(0x11);

    //set VDD to internal regulator
    ssd1322_send_command_data(VDDSelect, internalVDD);

    ssd1322_send_command_data(DisplayEnhancement, 0xA0);
    ssd1322_send_data(0xFD);

    //set brightness
    ssd1322_send_command_data(ContrastCurrent, brightness);

    //set current divider
    ssd1322_send_command_data(MasterCurrent, currentDivider);


    //choose framebuffer
    ssd1322_send_command_data(ColumnAdress, columnStart);
    ssd1322_send_data(columnEnd);
    ssd1322_send_command_data(RowAdress, rowStart);
    ssd1322_send_data(rowEnd);


    // ssd1322_send_command(0xB9);                          // niveaux de gris linéaires
    // ssd1322_send_command(0xB1); ssd1322_send_data(0xE2);                  // durée des phases
    // ssd1322_send_command(0xD1); ssd1322_send_data(0xA2); ssd1322_send_data(0x20);      // enhancement B
    // ssd1322_send_command(0xBB); ssd1322_send_data(0x1F);                  // tension de précharge
    // ssd1322_send_command(0xB6); ssd1322_send_data(0x08);                  // durée de précharge
    // ssd1322_send_command(0xBE); ssd1322_send_data(0x07);                  // VCOMH
    // ssd1322_send_command(0xA6);                              // affichage normal
    // ssd1322_send_command(0xA9);  


    // start display
    ssd1322_send_command(DisplayOn);

    // Clean screen
    ssd1322_send_command(WriteRam); // write RAM
    for (int i = 0; i < 256/2 * 64; i++) { //fill with with pixel
        ssd1322_send_data(0x00);
    }


    // ssd1322_send_command(0x5C);                              // écriture RAM

    // PORTJ &= ~_BV(CS2);
    // PORTJ |= _BV(DC);
    // for (uint8_t y = 0; y < 64; y++) {
    //     for (uint16_t x = 0; x < 256; x += 2) {
    //         // 1 octet = 2 pixels de 4 bits
    //         uint8_t b = 0;
    //         if (pixel_on(x, y))
    //             b |= 0xF0;
    //         if (pixel_on(x + 1, y))
    //             b |= 0x0F;
    //         SPI_master_transmit(b);
    //     }
    // }
    // PORTJ |= _BV(CS2);

    screen_print_char('B' - 0x20, 50, 30);

}


void actualise_screen(){

}
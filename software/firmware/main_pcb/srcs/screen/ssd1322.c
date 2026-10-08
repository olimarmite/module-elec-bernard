#include "screen.h"
#include "font.h"
#include "ssd1322.h"



void ssd1322_reset(){
    //reset screen    
    PORTB &= ~(1 << ResetScreen);

    //check value needed
    _delay_ms(100);

    //restore normal operation
    PORTB |= (1 << ResetScreen);
    _delay_ms(100);

}

void ssd1322_send_command(uint8_t command){
    //DC and CS = 0
    PORTB &= ~((1 << CS2) | (1 << DC));
    
    //send command
    SPI_master_transmit(command);
    
    //set CS to 1;
    PORTB |= (1 << CS2);
}

void ssd1322_send_data(uint8_t data){
    //CS = 0
    PORTB &= ~(1 << CS2);
    //D/C = 1
    PORTB |= (1 << DC);

    //send data
    SPI_master_transmit(data);

    //set CS to 1;
    PORTB |= (1 << CS2);
}


void ssd1322_send_char(uint8_t data){

    //send data
    SPI_master_transmit(data);
}

void ssd1322_send_command_data(uint8_t command, uint8_t data){
    ssd1322_send_command(command);
    ssd1322_send_data(data);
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
    ssd1322_send_data(0x14);
    ssd1322_send_data(dualCom);

    //set VDD to internal regulator
    ssd1322_send_command_data(VDDSelect, internalVDD);

    ssd1322_send_command_data(DisplayEnhancement, 0xA0);
    ssd1322_send_data(0xFD);

    //set brightness
    ssd1322_send_command_data(ContrastCurrent, brightness);

    //set current divider
    ssd1322_send_command_data(MasterCurrent, currentDivider);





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

    // choose framebuffer
    ssd1322_send_command_data(ColumnAdress, columnStart);
    ssd1322_send_data(columnEnd);
    ssd1322_send_command_data(RowAdress, rowStart);
    ssd1322_send_data(rowEnd);

    ssd1322_send_command(WriteRam); // write RAM
    for (int i = 0; i < 256/2 * 64; i++) { //fill with with pixel
        ssd1322_send_data(0x00);
    }

    // screen_print_char(':' - 0x20, 50, 30);
    // screen_print_char(')' - 0x20, 53, 30);

}


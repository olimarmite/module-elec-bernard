#include "screen.h"

// void screen_init(){
//     //seting output for D/C, reset and CS2 respectively
//     DDRB |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

// }

// void ssd1322_reset(){
//     //reset screen    
//     PORTB &= ~(1 << ResetScreen);

//     //check value needed
//     _delay_us(100);

//     //restore normal operation
//     PORTB |= (1 << ResetScreen);
// }

// void ssd1322_send_command(uint8_t command){
//     //DC and CS = 0
//     PORTB &= ~((1 << CS2) | (1 << DC));
    
//     //send command
//     SPI_master_transmit(command);
    
//     //set CS to 1;
//     PORTB |= (1 << CS2);
// }

// void ssd1322_send_data(uint8_t data){
//     //CS = 0
//     PORTB &= ~(1 << CS2);
//     //D/C = 1
//     PORTB |= (1 << DC);

//     //send data
//     SPI_master_transmit(data);

//     //set CS to 1;
//     PORTB |= (1 << CS2);
// }


void screen_init(){
    //seting output for D/C, reset and CS2 respectively
    DDRJ |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

}

void ssd1322_reset(){
    //reset screen    
    PORTJ &= ~(1 << ResetScreen);

    //check value needed
    _delay_us(100);

    //restore normal operation
    PORTJ |= (1 << ResetScreen);
    _delay_us(100);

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

void ssd1322_init(){
    //unlock command
    ssd1322_send_command_data(CommandLock, unlock);

    //end display
    ssd1322_send_command(DisplayOff);

    //set ssd1322 clock
    ssd1322_send_command_data(DisplayClock, clockValue);

    //set up screen height 
    ssd1322_send_command_data(MuxRatio, screenHeight);

    //set display offset
    ssd1322_send_command_data(DisplayOffset, offset);

    //set start line
    ssd1322_send_command_data(DisplayStartLine, startLine);

    //set VDD to internal regulator
    ssd1322_send_command_data(FunctionSelection, internalVDD);

    //set brightness
    ssd1322_send_command_data(ContrastCurrent, brightness);

    //set current divider
    ssd1322_send_command_data(MasterCurrent, currentDivider);

    //set remap here
    ssd1322_send_command(0xA0);
    ssd1322_send_data(0x06);
    ssd1322_send_data(0x011);

    //choose framebuffer
    ssd1322_send_command_data(ColumnAdress, columnStart);
    ssd1322_send_data(columnEnd);
    ssd1322_send_command_data(RowAdress, rowStart);
    ssd1322_send_data(rowEnd);

    // Écriture effective des pixels
    ssd1322_send_command(WriteRam); // write RAM
    for (int i = 0; i < 480/2 * 64; i++) { //fill with with pixel
        ssd1322_send_data(0xFF);
    }

    //start display
    ssd1322_send_command(DisplayOn);
}



void actualise_screen(void *){

}
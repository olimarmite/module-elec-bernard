#include "screen.h"

void screen_init(){
    //seting output for D/C, reset and CS2 respectively
    DDRB |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

}

void ssd1322_reset(){
    //reset screen    
    PORTB &= ~(1 << ResetScreen);
    //restore normal operation
    PORTB |= (1 << ResetScreen);
}

void ssd1322_send_command(uint8_t command){
    //DC and CS = 0
    PORTB &= ~((1 << CS2) | (1 << DC))
    
    //send command
    SPI_master_transmit(command);
    
    //set CS to 1;
    PORTB |= (1 << CS2);
}

void ssd1322_send_data(uint8_t data){
    //CS = 0
    PORTB &= ~(1 << CS2)
    //D/C = 1
    PORTB |= (1 << DC)

    //send data
    SPI_master_transmit(data);

    //set CS to 1;
    PORTB |= (1 << CS2);
}

void ssd1322_init(){
    ssd1322_send_command(MuxRatio);
    ssd1322_send_data(0x3F)
}



void actualise_screen(void *){

}
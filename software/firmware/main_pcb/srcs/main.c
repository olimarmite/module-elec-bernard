#include "uart.h"
#include "max7219.h"
#include "spi.h"

# include "eyes.h"

void init()
{

    uart_init(MYUBRR);

    SPI_master_init();
    MAX7219_init();     
}



int main() {
    init();
    uart_printstr("Started !\n\r");
    
    while (1)
    {
      eyes_animate();
    }



}





#include <avr/interrupt.h>
#include "link.h"
#include "time.h"
#include "utils.h"

// Link test: "bonus boot", then "alive N" every second, relayed to the PC by the main
int main(void)
{
    time_init();
    link_init();
    sei();

    link_log_ln("bonus boot");

    uint16_t lastAlive = millis();
    uint16_t alive = 0;
    char text[16] = "alive ";

    while (1)
    {
        link_service_update();

        if (millis_since(lastAlive) > 1000 && !link_busy())
        {
            lastAlive = millis();
            ft_utoa(++alive, text + 6);
            link_log_ln(text);
        }
    }
}

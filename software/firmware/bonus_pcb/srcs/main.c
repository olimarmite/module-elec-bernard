#include <avr/interrupt.h>
#include "link.h"
#include "time.h"
#include "utils.h"

// Link test: logs every command from the main ("cmd PLAY", "cmd VOLUME 128"...)
static void log_command(const link_command_t *command)
{
    static char text[24];
    const char *name = "cmd unknown ";
    uint8_t number = command->type; // shown after unknown commands

    switch (command->type)
    {
    case MAIN_FRAME_PLAY: name = "cmd PLAY"; break;
    case MAIN_FRAME_PAUSE: name = "cmd PAUSE"; break;
    case MAIN_FRAME_NEXT: name = "cmd NEXT"; break;
    case MAIN_FRAME_PREV: name = "cmd PREV"; break;
    case MAIN_FRAME_VOLUME:
        name = "cmd VOLUME ";
        number = command->payload[0];
        break;
    default: break;
    }

    uint8_t i = 0;
    while (name[i])
    {
        text[i] = name[i];
        i++;
    }
    text[i] = '\0';
    if (name[i - 1] == ' ') // followed by a number
    {
        ft_utoa(number, text + i);
    }
    link_log_ln(text);
}

int main(void)
{
    time_init();
    link_init();
    sei();

    link_log_ln("bonus boot");

    // Fake "playing" state every second (the main may reboot): the main sends
    // its buttons and volume to the source that plays
    static bonus_music_state_t fakeState = {BONUS_MUSIC_PLAYING, 0, 0, "bonus test", "bonus"};
    uint16_t lastState = millis();

    while (1)
    {
        link_service_update();

        if (millis_since(lastState) > 1000 && !link_busy())
        {
            lastState = millis();
            link_send(BONUS_FRAME_MUSIC_STATE, &fakeState, sizeof(fakeState));
        }

        // Logged once the link is free: a log is refused while a frame is going out
        if (link_has_command() && !link_busy())
        {
            log_command(link_get_command());
            link_clear_command();
        }
    }
}

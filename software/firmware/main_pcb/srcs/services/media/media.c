
#include "api_uart.h"
#include "uart.h"
#include <stdint.h>
#include "media.h"
#include "bonus_api.h"
#include "volume.h"

media_state_t mediaState;

#define NULL ((void *)0)

void	*ft_memcpy(void *dest, const void *src, unsigned int n)
{
	uint8_t		i;
	const char	*s;
	char		*d;

	s = src;
	d = dest;
	i = 0;
	if ((dest == NULL && src == NULL))
		return (NULL);
	while (i < n)
	{
		d[i] = s[i];
		i++;
	}
	return (dest);
}

void media_state_print(void)
{
    uart_printstr("status: ");
    uart_print_nbr((unsigned long)mediaState.status);
    uart_printstr("\r\n");

    uart_printstr("duration: ");
    uart_print_nbr((unsigned long)mediaState.duration);
    uart_printstr("\r\n");

    uart_printstr("position: ");
    uart_print_nbr((unsigned long)mediaState.position);
    uart_printstr("\r\n");

    uart_printstr("title: ");
    uart_printstr(mediaState.title);
    uart_printstr("\r\n");

    uart_printstr("artist: ");
    uart_printstr(mediaState.artistName);
    uart_printstr("\r\n");
}

/* The source that last said it plays gets the buttons, the volume and the
 * screen; the other one's state is ignored meanwhile. Until the PC has said
 * anything, a bonus with a card is the source (it starts paused). */
static media_source_t activeSource = MEDIA_SOURCE_PC;
static uint8_t pcSeen;

// 1 if the state from `source` is taken (it may become the active source,
// it then gets the current volume: it only goes out when the knob moves)
static uint8_t media_take_state_from(media_source_t source, uint8_t status)
{
    if (activeSource != source
        && (status == MEDIA_PLAYING
            || (source == MEDIA_SOURCE_BONUS && !pcSeen && status != MEDIA_NO_MEDIA)))
    {
        activeSource = source;
        media_change_volume(volume_get());
    }
    return activeSource == source;
}

static void media_update_from_pc(void)
{
    command_state_t *command = api_uart_get_received_command();

    if (command->status == COMMAND_MEDIA_UPDATE_RECEIVED)
    {
        api_media_update_t *data = command->mediaUpdate;

        pcSeen = 1;
        if (!media_take_state_from(MEDIA_SOURCE_PC, data->status))
        {
            api_uart_clear_received_command();
            return;
        }

        _Static_assert(sizeof(mediaState.title) == sizeof(data->title),
                       "mediaState.title and api_media_update_t.title size mismatch");
        _Static_assert(sizeof(mediaState.artistName) == sizeof(data->artist),
                       "mediaState.artistName and api_media_update_t.artist size mismatch");

        mediaState.status = data->status; // TODO add Sanitize
        mediaState.duration = data->duration;
        mediaState.position = data->position;
        ft_memcpy(mediaState.title, data->title, sizeof(mediaState.title));
        ft_memcpy(mediaState.artistName, data->artist, sizeof(mediaState.artistName));
        mediaState.title[sizeof(mediaState.title) - 1] = 0;
        mediaState.artistName[sizeof(mediaState.artistName) - 1] = 0;

        media_state_print();

        api_uart_clear_received_command();
    }
}

static void media_update_from_bonus(void)
{
    if (!bonus_api_has_received())
        return;

    const bonus_link_frame_t *frame = bonus_api_get_received();

    switch (frame->type)
    {
    case BONUS_FRAME_MUSIC_STATE:
    {
        const bonus_music_state_t *data = &frame->musicState;

        _Static_assert(sizeof(mediaState.title) == sizeof(data->title),
                       "mediaState.title and bonus_music_state_t.title size mismatch");
        _Static_assert(sizeof(mediaState.artistName) == sizeof(data->artist),
                       "mediaState.artistName and bonus_music_state_t.artist size mismatch");

        if (frame->len != sizeof(bonus_music_state_t) || data->status > MEDIA_STOPPED
            || !media_take_state_from(MEDIA_SOURCE_BONUS, data->status))
            break;
        mediaState.status = data->status;
        mediaState.duration = data->duration;
        mediaState.position = data->position;
        ft_memcpy(mediaState.title, data->title, sizeof(mediaState.title));
        ft_memcpy(mediaState.artistName, data->artist, sizeof(mediaState.artistName));
        mediaState.title[sizeof(mediaState.title) - 1] = 0;
        mediaState.artistName[sizeof(mediaState.artistName) - 1] = 0;
        break;
    }
    case BONUS_FRAME_SD_CARD_INSERTED:
        uart_printstr("bonus: SD card inserted\r\n");
        break;
    case BONUS_FRAME_SD_CARD_REMOVED:
        uart_printstr("bonus: SD card removed\r\n");
        break;
    default:
        break;
    }
    bonus_api_clear_received();
}

void media_update()
{
    media_update_from_pc();
    media_update_from_bonus();
}

void media_pause() {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_pause();
    else if (mediaState.status == MEDIA_PLAYING)
        bonus_api_send_pause();
    else
        bonus_api_send_play();
}

void media_next() {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_next();
    else
        bonus_api_send_next();
}

void media_previous() {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_previous();
    else
        bonus_api_send_previous();
}

void media_change_volume(uint8_t volume) {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_volume(volume);
    else
        bonus_api_send_volume(volume);
}

media_state_t const* media_get_state()
{
    return &mediaState;
}
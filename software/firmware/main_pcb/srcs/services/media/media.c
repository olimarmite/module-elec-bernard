
#include "api_uart.h"
#include "uart.h"
#include <stdint.h>

typedef enum
{
    MEDIA_NO_MEDIA,
    MEDIA_PLAYING,
    MEDIA_STOPPED,
}
media_status_t;

typedef struct 
{
    media_status_t status;
    uint16_t duration;
    uint16_t position;
    char title[64];
    char artistName[64];
    uint16_t lastUpdateTime;
}
media_state_t;

media_state_t mediaState;

#define NULL ((void *)0)

static void	*ft_memcpy(void *dest, const void *src, unsigned int n)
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

void media_update()
{
    command_state_t *command = api_uart_get_received_command();

    if (command->status == COMMAND_MEDIA_UPDATE_RECEIVED)
    {
        api_media_update_t *data = command->mediaUpdate;

        _Static_assert(sizeof(mediaState.title) == sizeof(data->title),
                       "mediaState.title and api_media_update_t.title size mismatch");
        _Static_assert(sizeof(mediaState.artistName) == sizeof(data->artist),
                       "mediaState.artistName and api_media_update_t.artist size mismatch");

        mediaState.status = data->status; // TODO add Sanitize
        mediaState.duration = data->duration;
        mediaState.position = data->position;
        ft_memcpy(mediaState.title, data->title, sizeof(mediaState.title));
        ft_memcpy(mediaState.artistName, data->artist, sizeof(mediaState.artistName));

        media_state_print();

        api_uart_clear_received_command();
    }
}

void media_pause() {
    api_uart_media_send_pause();
}

void media_change_volume(uint8_t volume) {
    api_uart_media_send_volume(volume);
}
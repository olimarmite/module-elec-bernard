#ifndef API_UART
# define API_UART

#include <stdint.h>

void log_error(const char *str);
void log_debug(const char *str);

void api_uart_tick();


typedef struct
{
    uint8_t cursorPosition;
    uint8_t buffer[255];
} sized_buffer_t;


typedef struct {
    char     title[64];
    char     artist[64];
    uint8_t  status;
    uint16_t position;
    uint16_t duration;
} api_media_update_t;

typedef enum {
    NO_COMMAND_RECEIVED,
    COMMAND_MEDIA_UPDATE_RECEIVED,
    COMMAND_CONTROL_RECEIVED,
} command_status_t;

typedef enum {
    SERVER_COMMAND_MEDIA_PAUSE = 'P',
    SERVER_COMMAND_MEDIA_NEXT = 'N',
    SERVER_COMMAND_MEDIA_PREVIOUS = 'B',
} server_command_type_t;

typedef struct
{
    command_status_t status;
    union {
        uint8_t *buffer;
        api_media_update_t *mediaUpdate;
        server_command_type_t control;
    };
} command_state_t;


command_state_t *api_uart_get_received_command(void);
void api_uart_clear_received_command(void);


// Media Command
void api_uart_media_send_pause();
void api_uart_media_send_volume(uint8_t volume);
void api_uart_media_send_previous();
void api_uart_media_send_next();
void api_uart_media_send_local_update(api_media_update_t *mediaState);

#endif
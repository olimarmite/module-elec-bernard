#include "api_uart.h"
# include "uart.h"
# include "utils.h"
# include "time.h"


# define STX 0x02 // Start of Text
# define ETX 0x03 // End of Text
# define EOT 0x04 // End of Transmission

# define PAYLOAD_TIMEOUT 500

// Response
# define NAK 0x15  // negative ack (Error)
# define ACK 0x06  // acknowledge (Success)


void log_debug(const char *str)
{
    uart_printstr("DEBUG:");
    uart_printstr(str);
    uart_printstr("\n\r");
}

void log_error(const char *str)
{
    uart_printstr("ERROR:");
    uart_printstr(str);
    uart_printstr("\n\r");
}


// ----------

typedef enum {
    SUCCESS,
    BUFFER_FULL
} sized_buffer_error_t;


// Return 1 on fail 
sized_buffer_error_t sized_buffer_append(sized_buffer_t *sizedBuffer, uint8_t data)
{
    if (sizedBuffer->cursorPosition >= ARRAY_SIZE(sizedBuffer->buffer))
    {
        return BUFFER_FULL;
    }
    sizedBuffer->buffer[sizedBuffer->cursorPosition] = data;
    sizedBuffer->cursorPosition ++;
    return SUCCESS;
};


void sized_buffer_reset(sized_buffer_t *sizedBuffer)
{
    sizedBuffer->cursorPosition = 0;
    sizedBuffer->buffer[0] = 0;
}

sized_buffer_t readBuffer = {0, {0}};


// ----------



// -----------

typedef void (*handler_function)(uint8_t data);

typedef enum {
    WAITING_COMMAND_MODE,
    PING_COMMAND_MODE,
    ECHO_COMMAND_MODE,
    ECHO_COMMAND_LISTEN_MODE,
    MEDIA_UPDATE_COMMAND_MODE,
    MEDIA_UPDATE_COMMAND_LISTEN_MODE,
    MEDIA_CONTROL_PAUSE_COMMAND_MODE,
    MEDIA_CONTROL_NEXT_COMMAND_MODE,
    MEDIA_CONTROL_PREVIOUS_COMMAND_MODE,
    RECEIVED_COMMAND_MODE,
} mode_id_t;


typedef enum {
    CLIENT_COMMAND_MEDIA_PAUSE =  'p',
    CLIENT_COMMAND_MEDIA_VOLUME =  'v',
    CLIENT_COMMAND_MEDIA_NEXT =  'n',
    CLIENT_COMMAND_MEDIA_PREVIOUS =  'b',
    CLIENT_COMMAND_LOCAL_MEDIA_UPDATE = 'l'
} client_command_type_t;


typedef union {
    uint8_t byte[];
    struct {
        uint8_t volume;
    } media_change_volume;
    struct {
        api_media_update_t state;
    } local_media_update;
} client_command_payload_t;


typedef struct {
    client_command_type_t type;
    uint8_t playloadSize;
    client_command_payload_t playload;
} client_command_t;

typedef struct  {
    mode_id_t mode;

    handler_function handler;
    const char *mode_name;
    uint8_t playload;
} mode_t;


static struct {
    mode_id_t currentMode;
    command_state_t commandsState;
    uint16_t lastReceivedTime;
} apiStatus = {WAITING_COMMAND_MODE};


void send_command(client_command_t clientCommand)
{
    uart_tx(STX);
    uart_tx(clientCommand.type); // TODO maybe differ the real sending
    for (uint8_t i = 0; i < clientCommand.playloadSize; i ++) {
        uart_tx(clientCommand.playload.byte[i]);
    }
    uart_tx(ETX);
}

static uint8_t api_uart_handle_timeout()
{
    if (apiStatus.currentMode != WAITING_COMMAND_MODE
        && millis_since(apiStatus.lastReceivedTime) > PAYLOAD_TIMEOUT)
    {
        log_error("Command timeout");
        sized_buffer_reset(&readBuffer);
        apiStatus.currentMode = WAITING_COMMAND_MODE;
        apiStatus.commandsState.status = NO_COMMAND_RECEIVED;
        return 1;
    }
    return 0;
}

void waiting_mode_handler(uint8_t data);
void ping_mode_handler(uint8_t data);
void echo_mode_handler(uint8_t data);
void echo_listen_mode_handler(uint8_t data);
void received_mode_handler(uint8_t data);
void media_update_mode_handler(uint8_t data);
void media_update_listen_mode_handler(uint8_t data);
void media_control_pause_mode_handler(uint8_t data);
void media_control_next_mode_handler(uint8_t data);
void media_control_previous_mode_handler(uint8_t data);



const mode_t modeList[] = {
    [WAITING_COMMAND_MODE]={WAITING_COMMAND_MODE, waiting_mode_handler ,"WAITING_COMMAND_MODE", 0},
    [PING_COMMAND_MODE]={PING_COMMAND_MODE, ping_mode_handler ,"PING_COMMAND_MODE", 'p'},
    [ECHO_COMMAND_MODE]={ECHO_COMMAND_MODE, echo_mode_handler ,"ECHO_COMMAND_MODE", 'e'},
    [ECHO_COMMAND_LISTEN_MODE]={ECHO_COMMAND_LISTEN_MODE, echo_listen_mode_handler ,"ECHO_COMMAND_LISTEN_MODE", 0},
    [MEDIA_UPDATE_COMMAND_LISTEN_MODE]={MEDIA_UPDATE_COMMAND_LISTEN_MODE, media_update_listen_mode_handler ,"ECHO_COMMAND_LISTEN_MODE", 'm'},
    [MEDIA_UPDATE_COMMAND_MODE]={MEDIA_UPDATE_COMMAND_MODE, media_update_mode_handler ,"ECHO_COMMAND_LISTEN_MODE", 'm'},
    [MEDIA_CONTROL_PAUSE_COMMAND_MODE]={MEDIA_CONTROL_PAUSE_COMMAND_MODE, media_control_pause_mode_handler ,"MEDIA_CONTROL_COMMAND_MODE", SERVER_COMMAND_MEDIA_PAUSE},
    [MEDIA_CONTROL_NEXT_COMMAND_MODE]={MEDIA_CONTROL_NEXT_COMMAND_MODE, media_control_next_mode_handler ,"MEDIA_CONTROL_COMMAND_MODE", SERVER_COMMAND_MEDIA_NEXT},
    [MEDIA_CONTROL_PREVIOUS_COMMAND_MODE]={MEDIA_CONTROL_PREVIOUS_COMMAND_MODE, media_control_previous_mode_handler ,"MEDIA_CONTROL_COMMAND_MODE", SERVER_COMMAND_MEDIA_PREVIOUS},
    [RECEIVED_COMMAND_MODE]={RECEIVED_COMMAND_MODE, received_mode_handler ,"WAITING_COMMAND_MODE", 0},

};

// WAITING_COMMAND -------------

void waiting_mode_handler(uint8_t data)
{
    for (uint8_t i = 0; i < ARRAY_SIZE(modeList); ++i) {
        if (modeList[i].playload == data && data != 0)
        {
            // Mode match 
            apiStatus.currentMode = modeList[i].mode;
            modeList[i].handler(data);
            return;
        }
    }
    log_error("Invalid command");
}

// RECEIVED_COMMAND -------------

void received_mode_handler(uint8_t data)
{
    log_error("Command queue busy");
}


// PING -------------
void ping_mode_handler(uint8_t data)
{
    uart_printstr("PONG\n\r");
    apiStatus.commandsState.status = NO_COMMAND_RECEIVED;
    apiStatus.currentMode = WAITING_COMMAND_MODE;
}


// ECHO --------------

void echo_mode_handler(uint8_t data)
{
    uart_printstr("Echo Mode activated\n\r");
    apiStatus.currentMode = ECHO_COMMAND_LISTEN_MODE;
}


void echo_listen_mode_handler(uint8_t data)
{
    if (data == EOT || sized_buffer_append(&readBuffer, data) == BUFFER_FULL)
    {
        for (uint8_t i = 0; i < readBuffer.cursorPosition; ++i) {
            uart_tx(readBuffer.buffer[i]);
        }
        sized_buffer_reset(&readBuffer);
        return;
    }
}


// MEDIA --------------




void api_uart_media_send_local_update(api_media_update_t *mediaState)
{
    client_command_t command;
    command.type = CLIENT_COMMAND_LOCAL_MEDIA_UPDATE;
    command.playloadSize = sizeof(command.playload.local_media_update);
    ft_memcpy(command.playload.byte, mediaState, sizeof(command.playload.local_media_update));
    send_command(command);
}


void api_uart_media_send_pause()
{
    client_command_t command;
    command.type = CLIENT_COMMAND_MEDIA_PAUSE;
    command.playloadSize = 0;
    send_command(command);
}


void api_uart_media_send_next()
{
    client_command_t command;
    command.type = CLIENT_COMMAND_MEDIA_NEXT;
    command.playloadSize = 0;
    send_command(command);
}


void api_uart_media_send_previous()
{
    client_command_t command;
    command.type = CLIENT_COMMAND_MEDIA_PREVIOUS;
    command.playloadSize = 0;
    send_command(command);
}

void api_uart_media_send_volume(uint8_t volume)
{
    client_command_t command;
    command.type = CLIENT_COMMAND_MEDIA_VOLUME;
    command.playloadSize = sizeof(command.playload.media_change_volume);
    command.playload.media_change_volume.volume = volume;
    send_command(command);
}

void media_update_mode_handler(uint8_t data)
{
    uart_printstr("media Mode activated\n\r");
    apiStatus.currentMode = MEDIA_UPDATE_COMMAND_LISTEN_MODE;
}

// MEDIA CONTROL --------------
// The API only stores a control: media polls it and acts

void media_control_pause_mode_handler(uint8_t data)
{
    apiStatus.commandsState.status = COMMAND_CONTROL_RECEIVED;
    apiStatus.commandsState.control = SERVER_COMMAND_MEDIA_PAUSE;
    apiStatus.currentMode = RECEIVED_COMMAND_MODE;
}

void media_control_next_mode_handler(uint8_t data)
{
    apiStatus.commandsState.status = COMMAND_CONTROL_RECEIVED;
    apiStatus.commandsState.control = SERVER_COMMAND_MEDIA_NEXT;
    apiStatus.currentMode = RECEIVED_COMMAND_MODE;
}

void media_control_previous_mode_handler(uint8_t data)
{
    apiStatus.commandsState.status = COMMAND_CONTROL_RECEIVED;
    apiStatus.commandsState.control = SERVER_COMMAND_MEDIA_PREVIOUS;
    apiStatus.currentMode = RECEIVED_COMMAND_MODE;
}


void media_update_listen_mode_handler(uint8_t data)
{
    _Static_assert(sizeof(api_media_update_t) <= sizeof(readBuffer.buffer),
                   "api_media_update_t bigger thanreadBuffer");
    sized_buffer_append(&readBuffer, data);
    if (readBuffer.cursorPosition >= sizeof(api_media_update_t))
    {

        apiStatus.currentMode = RECEIVED_COMMAND_MODE;
        apiStatus.commandsState.status = COMMAND_MEDIA_UPDATE_RECEIVED;
        apiStatus.commandsState.buffer = &readBuffer.buffer[0];
    }
}

// --------------


command_state_t *api_uart_get_received_command(void)
{
    return &apiStatus.commandsState;
}

void api_uart_clear_received_command(void)
{
    // return apiStatus.commandsState;
    sized_buffer_reset(&readBuffer);
    apiStatus.currentMode = WAITING_COMMAND_MODE;
    apiStatus.commandsState.status = NO_COMMAND_RECEIVED;

}


void api_uart_tick()
{
    if (uart_has_received_data() == 0)
    {
        api_uart_handle_timeout();   
        return;
    }

    uint8_t data = uart_rx();
    uart_tx(ACK);
    apiStatus.lastReceivedTime = millis();
    modeList[apiStatus.currentMode].handler(data);
}

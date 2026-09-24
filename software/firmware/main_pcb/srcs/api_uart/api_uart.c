# include "uart.h"

#define ARRAY_SIZE(array) sizeof(array) / sizeof(array[0])


# define STX 0x02 // Start of Text
# define ETX 0x03 // End of Text
# define EOT 0x04 // End of Text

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

typedef struct
{
    uint8_t cursorPosition;
    uint8_t buffer[10];
} sized_buffer_t;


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

// ----------



typedef void (*handler_function)(uint8_t data);

typedef enum {
    WAITING_COMMAND_MODE,
    PING_COMMAND_MODE,
    ECHO_COMMAND_MODE,
    ECHO_COMMAND_LISTEN_MODE,
} mode_id_t;

typedef struct  {
    mode_id_t mode;

    handler_function handler;
    const char *mode_name;
    uint8_t playload;
} mode_t;


static struct {
    mode_id_t currentMode;
} apiStatus = {WAITING_COMMAND_MODE};


void waiting_mode_handler(uint8_t data);
void ping_mode_handler(uint8_t data);
void echo_mode_handler(uint8_t data);
void echo_listen_mode_handler(uint8_t data);

const mode_t modeList[] = {
    {WAITING_COMMAND_MODE, waiting_mode_handler ,"WAITING_COMMAND_MODE", 0},
    {PING_COMMAND_MODE, ping_mode_handler ,"PING_COMMAND_MODE", 'p'},
    {ECHO_COMMAND_MODE, echo_mode_handler ,"ECHO_COMMAND_MODE", 'e'},
    {ECHO_COMMAND_LISTEN_MODE, echo_listen_mode_handler ,"ECHO_COMMAND_LISTEN_MODE", 0},
    {ECHO_COMMAND_LISTEN_MODE, echo_listen_mode_handler ,"ECHO_COMMAND_LISTEN_MODE", 0}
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

// PING -------------
void ping_mode_handler(uint8_t data)
{
    uart_printstr("PONG\n\r");
    apiStatus.currentMode = WAITING_COMMAND_MODE;
}


// ECHO --------------

void echo_mode_handler(uint8_t data)
{
    uart_printstr("Echo Mode activated\n\r");
    apiStatus.currentMode = ECHO_COMMAND_LISTEN_MODE;
}

sized_buffer_t readBuffer = {0, {0}};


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

// --------------




void api_uart_tick()
{
    if (uart_has_received_data() == 0)
    {
        return;        
    }

    uint8_t data = uart_rx();
    modeList[apiStatus.currentMode].handler(data);
}

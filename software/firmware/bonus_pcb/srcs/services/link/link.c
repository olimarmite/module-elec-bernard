#include "link.h"
#include "uart.h"
#include "time.h"

#define FRAME_HEADER_SIZE 3 // SOF, type, len

static struct
{
    uint8_t buffer[FRAME_HEADER_SIZE + BONUS_LINK_MAX_PAYLOAD];
    uint8_t len;      // 0 = nothing to send
    uint8_t sent;     // bytes written to the UART
    uint16_t sentTime; // millis() of the last byte written, for the ACK timeout
} tx;

enum {
    STEP_SOF,
    STEP_TYPE,
    STEP_LEN,
    STEP_PAYLOAD,
};

static struct
{
    uint8_t step;
    uint8_t cursor;
    link_command_t command; // filled by the parser, exposed once complete
    uint8_t ready;          // command complete, parser paused until cleared
} rx;

void link_init(void)
{
    uart_init(BONUS_LINK_BAUD);
}

uint8_t link_busy(void)
{
    return tx.len != 0;
}

uint8_t link_send(bonus_frame_type_t type, const void *payload, uint8_t len)
{
    const uint8_t *bytes = payload;

    if (link_busy() || len > BONUS_LINK_MAX_PAYLOAD)
    {
        return 0;
    }
    tx.buffer[0] = BONUS_LINK_SOF;
    tx.buffer[1] = type;
    tx.buffer[2] = len;
    for (uint8_t i = 0; i < len; i++)
    {
        tx.buffer[FRAME_HEADER_SIZE + i] = bytes[i];
    }
    tx.sent = 0;
    tx.len = FRAME_HEADER_SIZE + len;
    return 1;
}

static uint8_t text_len(const char *str, uint8_t max)
{
    uint8_t len = 0;

    while (str[len] && len < max)
    {
        len++;
    }
    return len;
}

uint8_t link_log(const char *str)
{
    return link_send(BONUS_FRAME_FORWARD, str, text_len(str, BONUS_LINK_MAX_PAYLOAD));
}

// Same, with "\r\n" added to the frame before it starts going out
uint8_t link_log_ln(const char *str)
{
    uint8_t len = text_len(str, BONUS_LINK_MAX_PAYLOAD - 2);

    if (!link_send(BONUS_FRAME_FORWARD, str, len))
    {
        return 0;
    }
    tx.buffer[FRAME_HEADER_SIZE + len] = '\r';
    tx.buffer[FRAME_HEADER_SIZE + len + 1] = '\n';
    tx.buffer[2] = len + 2;
    tx.len += 2;
    return 1;
}

// Outside a frame the main only sends ACKs for our frames
static void parse_byte(uint8_t data)
{
    switch (rx.step)
    {
    case STEP_SOF:
        if (data == BONUS_LINK_SOF)
        {
            rx.step = STEP_TYPE;
        }
        else if (data == BONUS_LINK_ACK && link_busy() && tx.sent == tx.len)
        {
            tx.len = 0; // the main took our frame
        }
        break;

    case STEP_TYPE:
        rx.command.type = data;
        rx.step = STEP_LEN;
        break;

    case STEP_LEN:
        rx.command.len = data;
        rx.cursor = 0;
        if (data > LINK_COMMAND_MAX_PAYLOAD)
        {
            rx.step = STEP_SOF; // not for us: dropped
        }
        else if (data == 0)
        {
            rx.step = STEP_SOF;
            rx.ready = 1;
        }
        else
        {
            rx.step = STEP_PAYLOAD;
        }
        break;

    case STEP_PAYLOAD:
        rx.command.payload[rx.cursor++] = data;
        if (rx.cursor == rx.command.len)
        {
            rx.step = STEP_SOF;
            rx.ready = 1;
        }
        break;
    }
}

uint8_t link_has_command(void)
{
    return rx.ready;
}

const link_command_t *link_get_command(void)
{
    return &rx.command;
}

void link_clear_command(void)
{
    rx.ready = 0;
}

void link_service_update(void)
{
    // Bytes wait in the UART ring while a command is not cleared
    while (!rx.ready && uart_has_rx())
    {
        parse_byte(uart_rx());
    }

    if (!link_busy())
    {
        return;
    }
    if (tx.sent < tx.len)
    {
        if (uart_can_tx())
        {
            uart_tx(tx.buffer[tx.sent++]);
            tx.sentTime = millis();
        }
        return;
    }
    if (millis_since(tx.sentTime) > LINK_ACK_TIMEOUT)
    {
        tx.len = 0; // no ACK: the main is busy or gone, give up
    }
}

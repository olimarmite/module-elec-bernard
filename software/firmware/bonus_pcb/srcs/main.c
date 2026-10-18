#include <avr/interrupt.h>
#include "i2s.h"
#include "link.h"
#include "time.h"
#include "utils.h"

/* LRCLK offset test (build with I2S_PROBE=1): the I2S is stopped and
 * started again 8 times, and each time the offset between the LRCLK edge
 * and the left MSB is measured and logged. It must be the same every time
 * (then it goes in I2S_LRCLK_OFFSET). The amp is not needed. */

// Keeps the link going and the ring full of the probe pattern (left MSB only)
static void service(void)
{
    link_service_update();
    while (i2s_free_frames())
    {
        i2s_write_frame((int16_t)0x8000, 0);
    }
}

static void wait_ms(uint16_t ms)
{
    uint16_t start = millis();

    while (millis_since(start) < ms)
    {
        service();
    }
}

static void log_wait(const char *text)
{
    while (link_busy())
    {
        service();
    }
    link_log_ln(text);
}

static void log_offset(uint8_t round, int16_t offset)
{
    char text[40];
    char *end = ft_utoa(round, ft_strcpy_end(text, "start ")) ;

    while (*end)
    {
        end++;
    }
    if (offset == I2S_PROBE_NOT_FOUND)
    {
        ft_strcpy_end(end, ": edge not found");
    }
    else
    {
        end = ft_strcpy_end(end, offset < 0 ? ": LRCLK early by " : ": LRCLK late by ");
        ft_utoa(offset < 0 ? -offset : offset, end);
        while (*end)
        {
            end++;
        }
        ft_strcpy_end(end, " cycles");
    }
    log_wait(text);
}

int main(void)
{
    time_init();
    link_init();
    i2s_init();
    sei();

    log_wait("bonus boot, LRCLK probe");

    while (1)
    {
        for (uint8_t round = 1; round <= 8; round++)
        {
            i2s_stop();
            wait_ms(5);
            i2s_start();
            wait_ms(20);
            log_offset(round, i2s_probe_measure());
        }
        wait_ms(3000);
    }
}

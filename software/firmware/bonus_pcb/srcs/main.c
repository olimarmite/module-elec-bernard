#include <avr/interrupt.h>
#include "i2c.h"
#include "link.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

/* TAS test: out of power-down, then every 2 s the amp is looked for and a
 * few registers are logged to the PC. The amp only answers with PVDD on. */

// Test only: blocking, keeps the link going
static void wait_ms(uint16_t ms)
{
    uint16_t start = millis();

    while (millis_since(start) < ms)
    {
        link_service_update();
    }
}

static void log_wait(const char *text)
{
    while (link_busy())
    {
        link_service_update();
    }
    link_log_ln(text);
}

static void log_reg(const char *name, uint8_t reg)
{
    char text[48];
    char *end = ft_strcpy_end(text, name);
    uint8_t value;
    i2c_error_t error = tas5805m_read_reg(reg, &value);

    if (error == I2C_ERROR_OK)
    {
        ft_hex8(value, end);
    }
    else
    {
        ft_utoa(error, ft_strcpy_end(end, "error "));
    }
    log_wait(text);
}

static void tas_report(void)
{
    char text[24];

    if (!tas5805m_probe())
    {
        log_wait("TAS not found (PVDD on?)");
        return;
    }
    ft_hex8(tas5805m_address(), ft_strcpy_end(text, "TAS found "));
    log_wait(text);
    log_reg("TAS DIE_ID ", TAS5805M_REG_DIE_ID);
    log_reg("TAS POWER_STATE ", TAS5805M_REG_POWER_STATE);
    // Non-zero reset values: a read stuck at 0 would show here
    log_reg("TAS DEVICE_CTRL_2 (reset 0x10) ", TAS5805M_REG_DEVICE_CTRL_2);
    log_reg("TAS DIG_VOL (reset 0x30) ", TAS5805M_REG_DIG_VOL);

    // Write test: DIG_VOL to 0x50, read back, then back to its reset value
    if (tas5805m_write_reg(TAS5805M_REG_DIG_VOL, 0x50) != I2C_ERROR_OK)
    {
        log_wait("TAS write failed");
        return;
    }
    log_reg("TAS DIG_VOL after write 0x50: ", TAS5805M_REG_DIG_VOL);
    tas5805m_write_reg(TAS5805M_REG_DIG_VOL, 0x30);
    log_reg("TAS DIG_VOL restored: ", TAS5805M_REG_DIG_VOL);
}

int main(void)
{
    time_init();
    link_init();
    sei();

    log_wait("bonus boot");
    i2c_init(I2C_BDIV_400K);
    tas5805m_power_up();

    while (1)
    {
        tas_report();
        wait_ms(2000);
    }
}

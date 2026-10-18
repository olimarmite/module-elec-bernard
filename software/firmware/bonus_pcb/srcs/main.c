#include <avr/interrupt.h>
#include "i2c.h"
#include "link.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

/* TAS init test: once the amp answers (PVDD on), the start-up sequence up to
 * HiZ, then every 2 s its state, clock detection and faults logged to the
 * PC. No I2S clocks yet: a clock fault is expected. Init again if the amp
 * comes back after a PVDD loss. */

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

static void log_value(const char *name, uint8_t value)
{
    char text[40];

    ft_hex8(value, ft_strcpy_end(text, name));
    log_wait(text);
}

static void log_reg(const char *name, uint8_t reg)
{
    uint8_t value;

    if (tas5805m_read_reg(reg, &value) == I2C_ERROR_OK)
    {
        log_value(name, value);
    }
    else
    {
        log_wait("TAS read failed");
    }
}

static void tas_report(void)
{
    tas5805m_faults_t faults;

    log_reg("POWER_STATE (2 = HiZ) ", TAS5805M_REG_POWER_STATE);
    log_reg("CLKDET_STATUS ", TAS5805M_REG_CLKDET_STATUS);
    if (tas5805m_read_faults(&faults) != I2C_ERROR_OK)
    {
        log_wait("TAS faults read failed");
        return;
    }
    log_value("CHAN_FAULT ", faults.chanFault);
    log_value("GLOBAL_FAULT1 ", faults.globalFault1);
    log_value("GLOBAL_FAULT2 ", faults.globalFault2);
    log_value("OT_WARNING ", faults.otWarning);
    log_wait(tas5805m_fault_pin_active() ? "FAULTZ pin: fault" : "FAULTZ pin: ok");
}

int main(void)
{
    time_init();
    link_init();
    sei();

    log_wait("bonus boot");
    i2c_init(I2C_BDIV_400K);
    tas5805m_power_up();

    uint8_t initialized = 0;

    while (1)
    {
        if (!tas5805m_probe())
        {
            log_wait("TAS not found (PVDD on?)");
            initialized = 0;
        }
        else if (!initialized)
        {
            i2c_error_t error = tas5805m_init();
            log_value(error == I2C_ERROR_OK ? "TAS init ok, addr " : "TAS init failed, addr ",
                      tas5805m_address());
            initialized = (error == I2C_ERROR_OK);
        }
        if (initialized)
        {
            tas_report();
        }
        wait_ms(2000);
    }
}

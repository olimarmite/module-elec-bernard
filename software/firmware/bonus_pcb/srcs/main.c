#include <avr/interrupt.h>
#include "i2c.h"
#include "i2s.h"
#include "link.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

/* I2S test: the clocks run first and the ring is fed with silence all the
 * time. Once the amp answers: init, Play (volume muted, minimum gain),
 * latched faults cleared. Every 2 s: state, clock detection, detected
 * rate, faults and I2S underruns, logged to the PC. */

static uint8_t underruns;

// Keeps the link going and the I2S ring full of silence
static void service(void)
{
    link_service_update();
    while (i2s_free_frames())
    {
        i2s_write_frame(0, 0);
    }
    if (i2s_take_underrun() && underruns < 255)
    {
        underruns++;
    }
}

// Test only: blocking, keeps everything going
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

    log_reg("POWER_STATE (3 = Play) ", TAS5805M_REG_POWER_STATE);
    log_reg("CLKDET_STATUS (8 = PLL locked) ", TAS5805M_REG_CLKDET_STATUS);
    log_reg("FS_MON (9 = 48k class) ", TAS5805M_REG_FS_MON);
    if (tas5805m_read_faults(&faults) != I2C_ERROR_OK)
    {
        log_wait("TAS faults read failed");
        return;
    }
    log_value("GLOBAL_FAULT1 ", faults.globalFault1);
    log_value("CHAN_FAULT ", faults.chanFault);
    log_wait(tas5805m_fault_pin_active() ? "FAULTZ pin: fault" : "FAULTZ pin: ok");
    if (faults.globalFault1 || faults.chanFault)
    {
        // Latched: cleared now, the next report shows if it comes back
        tas5805m_clear_faults();
        log_wait("faults cleared");
    }
    log_value("I2S underruns ", underruns);
    underruns = 0;
}

static uint8_t tas_start(void)
{
    if (tas5805m_init() != I2C_ERROR_OK)
    {
        return 0;
    }
    wait_ms(5);
    tas5805m_set_state(TAS5805M_STATE_PLAY);
    wait_ms(10);
    tas5805m_clear_faults();
    log_value("TAS init + Play, addr ", tas5805m_address());
    return 1;
}

int main(void)
{
    time_init();
    link_init();
    i2s_init();
    sei();

    i2s_start(); // datasheet: the clocks before the amp's init
    log_wait("bonus boot");
    i2c_init(I2C_BDIV_400K);
    tas5805m_power_up();

    uint8_t started = 0;

    while (1)
    {
        if (!tas5805m_probe())
        {
            log_wait("TAS not found (PVDD on?)");
            started = 0;
        }
        else if (!started)
        {
            started = tas_start();
        }
        if (started)
        {
            tas_report();
        }
        wait_ms(2000);
    }
}

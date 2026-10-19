#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/pgmspace.h>
#include "i2c.h"
#include "i2s.h"
#include "link.h"
#include "media.h"
#include "player.h"
#include "speaker.h"
#include "speaker_eq.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

/* Bonus board: plays the SD card through the TAS5805M, as a media source
 * of the main board (media.h). Speaker protections inside the amp:
 * power cap (speaker.h) and fixed EQ (speaker_eq.h). */

#define AMP_CHECK_PERIOD 1000 // ms: PVDD lost and back

// Keeps the link going, the I2S ring full and the watchdog fed
static void service(void)
{
    __asm__ __volatile__("wdr");
    link_service_update();
    player_update();
}

// Blocking, keeps everything going (amp start-up only)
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

// Speaker EQ (high-pass, Linkwitz, low-pass) into BQ1..BQ3, from flash,
// each one read back: no Play without the speaker protection
static uint8_t tas_write_eq(void)
{
    uint8_t bytes[TAS5805M_BQ_BYTES];
    uint8_t back[TAS5805M_BQ_BYTES];

    for (uint8_t i = 0; i < SPEAKER_EQ_COUNT; i++)
    {
        memcpy_P(bytes, speakerEq[i], TAS5805M_BQ_BYTES);
        if (tas5805m_write_biquad(i, bytes) != I2C_ERROR_OK
            || tas5805m_read_biquad(i, back) != I2C_ERROR_OK
            || !ft_memeq(bytes, back, TAS5805M_BQ_BYTES))
        {
            log_wait("EQ read back wrong");
            return 0;
        }
    }
    return 1;
}

/* Amp start-up, at boot and when the amp comes back (PVDD).
 * Datasheet order: PDN released >= 5 ms before the I2S clocks, the clocks
 * running before the init. Plus, found on the board (2026-10-19):
 *   - PDN must be held low from the very start of main() (tas5805m_shutdown),
 *     a 20 ms pulse alone does not reset an amp left in Play
 *   - the clocks must be stopped and started once more before the init:
 *     after a single clean start the amp stays auto-muted (AUTOMUTE_STATE
 *     0x03, sees its input as zero) although data comes in. The previous
 *     firmware did it without knowing, by moving LRCLK during its calibration
 *     (without it, it was muted too). 3 cold boots out of 3 with sound. */
static uint8_t tas_start(void)
{
    i2s_stop();
    tas5805m_power_up(); // PDN low 20 ms, high, 10 ms
    i2s_start();
    wait_ms(100);
    i2s_stop();          // clocks started once more: see above
    wait_ms(5);
    i2s_start();
    wait_ms(100);
    if (!tas5805m_probe() || tas5805m_init() != I2C_ERROR_OK
        || !tas_write_eq()) // in HiZ, before any sound
    {
        return 0;
    }
    tas5805m_write_reg(TAS5805M_REG_AGAIN, SPEAKER_AGAIN); // init left the minimum
    if (media_apply_volume(1) != I2C_ERROR_OK) // volume and bass shelf
    {
        return 0;
    }
    wait_ms(5);
    tas5805m_set_state(TAS5805M_STATE_PLAY);
    wait_ms(10);
    tas5805m_clear_faults(); // the clock fault latched during the start-up
    return 1;
}

int main(void)
{
    tas5805m_shutdown(); // first thing: the amp off until it is started cleanly

    /* Watchdog 2 s: a stuck card or I2C bus resets the board (Urboot starts
     * the app at once after a watchdog reset). Fed by service(). The longest
     * waits stay well under: SD init ~1 s, amp start-up ~220 ms.
     * Urboot starts the app with a watchdog reset, which leaves it running:
     * set again here, before anything long. */
    MCUSR = 0;
    WDTCSR = (1 << WDCE) | (1 << WDE); // timed sequence: 4 cycles to write WDTCSR
    WDTCSR = (1 << WDE) | (1 << WDP2) | (1 << WDP1) | (1 << WDP0); // reset after 2 s

    time_init();
    link_init();
    i2s_init();
    sei();

    log_wait("bonus boot");
    i2c_init(I2C_BDIV_400K);

    uint8_t ampStarted = 0;
    uint16_t lastAmpCheck = millis();

    while (1)
    {
        service();
        media_update();
        if (millis_since(lastAmpCheck) >= AMP_CHECK_PERIOD)
        {
            lastAmpCheck = millis();
            if (ampStarted && !tas5805m_probe())
            {
                ampStarted = 0; // PVDD lost
                log_wait("amp lost (PVDD?)");
            }
            else if (!ampStarted)
            {
                // PDN is low until tas_start(): the amp only answers after it.
                // Without PVDD: tried again every second (~220 ms, silently)
                ampStarted = tas_start();
                if (ampStarted)
                {
                    log_wait("amp started");
                }
            }
        }
    }
}

#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/pgmspace.h>
#include "i2c.h"
#include "i2s.h"
#include "link.h"
#include "playlist.h"
#include "speaker.h"
#include "speaker_eq.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

/* Sound test: 440 Hz square wave at -20 dBFS, 1 s on / 1 s off, volume
 * -50 dB (barely audible, raise TEST_VOLUME to hear it). Speaker power cap
 * from speaker.h. Every 2 s: state, auto-mute, faults and I2S underruns
 * logged to the PC. */

#define TONE_HALF_PERIOD 47 // samples: 41667 / 440 / 2
#define TONE_LEVEL 3277     // -20 dBFS
#define TEST_VOLUME 0x94    // DIG_VOL -50 dB (0x30 = 0 dB, 0.5 dB per step, lower = louder)

static uint8_t underruns;
static uint8_t toneOn;

static int16_t next_sample(void)
{
    static uint8_t count;
    static int16_t level = TONE_LEVEL;

    if (!toneOn)
    {
        return 0;
    }
    if (++count >= TONE_HALF_PERIOD)
    {
        count = 0;
        level = -level;
    }
    return level;
}

// Keeps the link going and the I2S ring full
static void service(void)
{
    link_service_update();
    while (i2s_free_frames())
    {
        int16_t sample = next_sample();
        i2s_write_frame(sample, sample);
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
    char text[64]; // longest label + "0xNN"

    ft_hex8(value, ft_strcpy_end(text, name));
    log_wait(text);
}

static void tas_report(void)
{
    tas5805m_faults_t faults;
    uint8_t state;
    uint8_t automute;

    if (tas5805m_read_reg(TAS5805M_REG_POWER_STATE, &state) != I2C_ERROR_OK
        || tas5805m_read_reg(TAS5805M_REG_AUTOMUTE_STATE, &automute) != I2C_ERROR_OK
        || tas5805m_read_faults(&faults) != I2C_ERROR_OK)
    {
        log_wait("TAS read failed");
        return;
    }
    log_value("POWER_STATE (3 = Play) ", state);
    log_value("AUTOMUTE_STATE (0 = sound) ", automute);
    log_value("GLOBAL_FAULT1 ", faults.globalFault1);
    log_value("CHAN_FAULT ", faults.chanFault);
    log_value("I2S underruns ", underruns);
    underruns = 0;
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
// Card test: track count and the first tracks, "artist - title"
static void playlist_report(void)
{
    playlist_entry_t entry;
    char text[PLAYLIST_ARTIST_LEN + PLAYLIST_TITLE_LEN + 4];
    playlist_error_t error = playlist_open();

    log_value("playlist (0 = ok) ", error);
    log_value("tracks ", playlist_count());
    for (uint8_t i = 0; i < playlist_count() && i < 3; i++)
    {
        if (playlist_get(i, &entry) == PLAYLIST_OK)
        {
            char *end = ft_strncpy_end(text, entry.artist, PLAYLIST_ARTIST_LEN);
            end = ft_strcpy_end(end, " - ");
            ft_strncpy_end(end, entry.title, PLAYLIST_TITLE_LEN);
            log_wait(text);
        }
    }
}

// Speaker EQ (high-pass, Linkwitz, low-pass) into BQ1..BQ3, from flash
static i2c_error_t tas_write_eq(void)
{
    uint8_t bytes[TAS5805M_BQ_BYTES];
    i2c_error_t error = I2C_ERROR_OK;

    for (uint8_t i = 0; i < SPEAKER_EQ_COUNT && error == I2C_ERROR_OK; i++)
    {
        memcpy_P(bytes, speakerEq[i], TAS5805M_BQ_BYTES);
        error = tas5805m_write_biquad(i, bytes);
    }
    return error;
}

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
        || tas_write_eq() != I2C_ERROR_OK) // in HiZ, before any sound
    {
        return 0;
    }
    tas5805m_write_reg(TAS5805M_REG_AGAIN, SPEAKER_AGAIN); // init left the minimum
    tas5805m_write_reg(TAS5805M_REG_DIG_VOL, speaker_safe_volume(TEST_VOLUME));
    wait_ms(5);
    tas5805m_set_state(TAS5805M_STATE_PLAY);
    wait_ms(10);
    tas5805m_clear_faults(); // the clock fault latched during the start-up
    return 1;
}

int main(void)
{
    tas5805m_shutdown(); // first thing: the amp off until it is started cleanly

    // Watchdog off: Urboot starts the app with a watchdog reset, and a
    // watchdog reset leaves the watchdog running
    MCUSR = 0;
    WDTCSR = (1 << WDCE) | (1 << WDE); // timed sequence: 4 cycles to write WDTCSR
    WDTCSR = 0;

    time_init();
    link_init();
    i2s_init();
    sei();

    log_wait("bonus boot, 440 Hz test");
    i2c_init(I2C_BDIV_400K);

    uint8_t started = 0;

    while (1)
    {
        if (!started)
        {
            started = tas_start();
            if (!started)
            {
                log_wait("TAS not found (PVDD on?)");
            }
        }
        if (started)
        {
            toneOn = 1; // 1 s of tone, report in its middle, 1 s of silence
            wait_ms(500);
            tas_report();
            playlist_report();
            wait_ms(500);
            toneOn = 0;
            if (!tas5805m_probe())
            {
                started = 0; // PVDD lost: start again when it is back
            }
        }
        wait_ms(1000);
    }
}

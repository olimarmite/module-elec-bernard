#include "player.h"

#include "i2s.h"
#include "sd.h"

#define PLAYER_CHUNK 64 // bytes per SD read: ~70 us at 8 MHz, the I2S ring holds 1.5 ms
#define PLAYER_BYTES_PER_SECOND (I2S_SAMPLE_RATE * 2) // 16-bit mono

static player_status_t status;
static uint8_t currentTrack;
static playlist_entry_t entry;
static uint16_t skipLeft;  // header bytes before the PCM in the first sector
static uint32_t dataLeft;  // PCM bytes left in the track

/* The card stream is open only while playing: paused or stopped, the card
 * is free for other commands (media checks it is still there). It opens
 * again where the track was. */
static uint8_t open_stream(void)
{
    uint32_t offset = entry.dataOffset + ((entry.dataSize & ~1UL) - dataLeft); // even: 44 + whole samples

    skipLeft = offset % SD_BLOCK_SIZE;
    return sd_stream_start(entry.lba + offset / SD_BLOCK_SIZE) == SD_OK;
}

uint8_t player_start(uint8_t track, player_status_t startStatus)
{
    player_stop();
    if (playlist_get(track, &entry) != PLAYLIST_OK)
    {
        return 0;
    }
    currentTrack = track;
    dataLeft = entry.dataSize & ~1UL; // whole samples only
    if (startStatus == PLAYER_PLAYING && !open_stream())
    {
        return 0;
    }
    status = startStatus;
    return 1;
}

void player_stop(void)
{
    sd_stream_stop();
    status = PLAYER_STOPPED;
}

void player_pause(void)
{
    if (status == PLAYER_PLAYING)
    {
        sd_stream_stop();
        status = PLAYER_PAUSED;
    }
}

void player_resume(void)
{
    if (status == PLAYER_PAUSED)
    {
        status = open_stream() ? PLAYER_PLAYING : PLAYER_STOPPED; // card gone: stopped
    }
}

// Blocking: one directory read (~1 ms). Card gone: stopped
void player_next(void)
{
    if (status != PLAYER_STOPPED)
    {
        player_start(currentTrack + 1 < playlist_count() ? currentTrack + 1 : 0, status);
    }
}

void player_previous(void)
{
    if (status != PLAYER_STOPPED)
    {
        player_start(currentTrack ? currentTrack - 1 : playlist_count() - 1, status);
    }
}

// Silence while paused or stopped: the I2S ring is never empty
static void write_silence(void)
{
    while (i2s_free_frames())
    {
        i2s_write_frame(0, 0);
    }
}

void player_update(void)
{
    uint8_t buffer[PLAYER_CHUNK];
    uint8_t frames;

    if (status != PLAYER_PLAYING)
    {
        write_silence();
        return;
    }
    // One chunk per call: the main loop keeps running even if the card is slow
    if ((frames = i2s_free_frames()) == 0)
    {
        return;
    }

    uint8_t max = frames < PLAYER_CHUNK / 2 ? frames * 2 : PLAYER_CHUNK;

    if (skipLeft)
    {
        max = skipLeft < max ? skipLeft : max;
    }
    else if (dataLeft < max)
    {
        max = dataLeft;
    }

    int16_t count = sd_stream_read(buffer, max);
    if (count < 0)
    {
        player_stop(); // card error or removed
        return;
    }
    if (count == 0)
    {
        return; // next block not ready: next call
    }
    if (skipLeft)
    {
        skipLeft -= count;
        return;
    }
    for (uint8_t i = 0; i + 1 < count; i += 2)
    {
        int16_t sample = buffer[i] | (buffer[i + 1] << 8);
        i2s_write_frame(sample, sample);
    }
    dataLeft -= count;
    if (dataLeft == 0)
    {
        player_next();
    }
}

player_status_t player_status(void)
{
    return status;
}

uint8_t player_track(void)
{
    return currentTrack;
}

const playlist_entry_t *player_entry(void)
{
    return &entry;
}

uint16_t player_position(void)
{
    return ((entry.dataSize & ~1UL) - dataLeft) / PLAYER_BYTES_PER_SECOND;
}

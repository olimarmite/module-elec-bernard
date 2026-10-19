#include "player.h"

#include "i2s.h"
#include "sd.h"

#define PLAYER_CHUNK 64 // bytes per SD read: ~70 us at 8 MHz, the I2S ring holds 1.5 ms

static uint8_t playing;
static uint8_t currentTrack;
static playlist_entry_t entry;
static uint16_t skipLeft;  // header bytes before the PCM in the first sector
static uint32_t dataLeft;  // PCM bytes left in the track

uint8_t player_start(uint8_t track)
{
    player_stop();
    if (playlist_get(track, &entry) != PLAYLIST_OK
        || sd_stream_start(entry.lba + entry.dataOffset / SD_BLOCK_SIZE) != SD_OK)
    {
        return 0;
    }
    currentTrack = track;
    skipLeft = entry.dataOffset % SD_BLOCK_SIZE; // 44 from tools/sdcard.py: even
    dataLeft = entry.dataSize & ~1UL;            // whole samples only
    playing = 1;
    return 1;
}

void player_stop(void)
{
    sd_stream_stop();
    playing = 0;
}

static void next_track(void)
{
    uint8_t next = currentTrack + 1 < playlist_count() ? currentTrack + 1 : 0;

    player_start(next);
}

void player_update(void)
{
    uint8_t buffer[PLAYER_CHUNK];
    uint8_t frames;

    // One chunk per call: the main loop keeps running even if the card is slow
    if (playing && (frames = i2s_free_frames()) != 0)
    {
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
            next_track(); // blocking: one directory read (~1 ms)
        }
    }
}

uint8_t player_playing(void)
{
    return playing;
}

uint8_t player_track(void)
{
    return currentTrack;
}

const playlist_entry_t *player_entry(void)
{
    return &entry;
}

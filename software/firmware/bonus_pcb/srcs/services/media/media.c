#include "media.h"

#include "link.h"
#include "player.h"
#include "playlist.h"
#include "sd.h"
#include "speaker.h"
#include "tas5805m.h"
#include "time.h"
#include "utils.h"

static uint8_t volume = MEDIA_DEFAULT_VOLUME;
static uint8_t stateDirty = 1;   // MUSIC_STATE to send as soon as the link is free
static uint16_t lastState;
static uint16_t lastCardCheck;
static uint8_t cardThere;        // a playable card, as last told to the main
static uint8_t cardEventDirty;   // SD_CARD_INSERTED / REMOVED to send
static player_status_t lastStatus;
static uint8_t lastTrack;

/* Every MEDIA_CARD_CHECK: no card: opened again (starts paused on the first
 * track); paused: still there? (CSD read, the stream is closed). Playing:
 * a removed card stops the stream by itself (player_update). */
static void check_card(void)
{
    if (millis_since(lastCardCheck) < MEDIA_CARD_CHECK)
    {
        return;
    }
    lastCardCheck = millis();
    if (player_status() == PLAYER_STOPPED)
    {
        if (playlist_open() == PLAYLIST_OK)
        {
            player_start(0, PLAYER_PAUSED);
        }
    }
    else if (player_status() == PLAYER_PAUSED)
    {
        uint8_t csd[16];

        if (sd_read_csd(csd) != SD_OK)
        {
            player_stop();
        }
    }
}

static void handle_command(void)
{
    const link_command_t *command = link_get_command();

    switch (command->type)
    {
    case MAIN_FRAME_PLAY:
        player_resume();
        break;
    case MAIN_FRAME_PAUSE:
        player_pause();
        break;
    case MAIN_FRAME_NEXT:
        player_next();
        break;
    case MAIN_FRAME_PREV:
        player_previous();
        break;
    case MAIN_FRAME_VOLUME:
        if (command->len == 1)
        {
            volume = command->payload[0];
            tas5805m_write_reg(TAS5805M_REG_DIG_VOL, media_volume()); // no amp: nothing happens
        }
        break;
    default: // FORWARD: no console yet
        break;
    }
    link_clear_command();
    stateDirty = 1; // the main gets the result
}

static void send_state(void)
{
    bonus_music_state_t state;
    const playlist_entry_t *entry = player_entry();

    for (uint8_t i = 0; i < sizeof(state); i++)
    {
        ((uint8_t *)&state)[i] = 0; // strings NUL padded
    }
    switch (player_status())
    {
    case PLAYER_PLAYING:
        state.status = BONUS_MUSIC_PLAYING;
        break;
    case PLAYER_PAUSED:
        state.status = BONUS_MUSIC_PAUSED;
        break;
    default:
        state.status = BONUS_MUSIC_NO_MEDIA;
        ft_strcpy_end(state.title, "no SD card");
        break;
    }
    if (state.status != BONUS_MUSIC_NO_MEDIA)
    {
        state.position = player_position();
        state.duration = entry->durationMs / 1000;
        ft_strncpy_end(state.title, entry->title, PLAYLIST_TITLE_LEN);
        ft_strncpy_end(state.artist, entry->artist, PLAYLIST_ARTIST_LEN);
    }
    if (link_send(BONUS_FRAME_MUSIC_STATE, &state, sizeof(state)))
    {
        stateDirty = 0;
        lastState = millis();
    }
}

// One frame at a time: the card event first, then the state
static void send_card_event(void)
{
    if (link_send(cardThere ? BONUS_FRAME_SD_CARD_INSERTED : BONUS_FRAME_SD_CARD_REMOVED, 0, 0))
    {
        cardEventDirty = 0;
    }
}

void media_update(void)
{
    check_card();
    if (link_has_command())
    {
        handle_command();
    }
    if (player_status() != lastStatus || player_track() != lastTrack)
    {
        lastStatus = player_status();
        lastTrack = player_track();
        stateDirty = 1; // new track (end of the last one), card gone...
    }
    if ((player_status() != PLAYER_STOPPED) != cardThere)
    {
        cardThere = !cardThere;
        cardEventDirty = 1;
    }
    if (link_busy())
    {
        return;
    }
    if (cardEventDirty)
    {
        send_card_event();
    }
    else if (stateDirty || millis_since(lastState) >= MEDIA_STATE_PERIOD)
    {
        send_state();
    }
}

uint8_t media_volume(void)
{
    return speaker_safe_volume(speaker_volume(volume));
}

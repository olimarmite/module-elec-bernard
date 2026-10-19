#include "api_uart.h"
#include "uart.h"
#include <stdint.h>
#include "media.h"
#include "bonus_api.h"
#include "volume.h"
#include "utils.h"


/* Both sources are cached, so a source switch is instant. */
static media_state_t pcState;
static media_state_t bonusState;

static media_source_t activeSource = MEDIA_SOURCE_PC;
static uint8_t manualSource;
static uint8_t pickedHasMedia;


static media_state_t *media_active_state(void)
{
    return activeSource == MEDIA_SOURCE_PC ? &pcState : &bonusState;
}

static void media_state_print(const media_state_t *state)
{
    uart_printstr("status: ");
    uart_print_nbr((unsigned long)state->status);
    uart_printstr("\r\n");

    uart_printstr("duration: ");
    uart_print_nbr((unsigned long)state->duration);
    uart_printstr("\r\n");

    uart_printstr("position: ");
    uart_print_nbr((unsigned long)state->position);
    uart_printstr("\r\n");

    uart_printstr("title: ");
    uart_printstr(state->title);
    uart_printstr("\r\n");

    uart_printstr("artist: ");
    uart_printstr(state->artistName);
    uart_printstr("\r\n");
}

/* Copies a received state into one of the caches and terminates the strings. */
static void media_fill_state(media_state_t *state, uint8_t status, uint16_t duration,
                             uint16_t position, const char *title, const char *artist)
{
    state->status = status;
    state->duration = duration;
    state->position = position;
    ft_memcpy(state->title, title, sizeof(state->title));
    ft_memcpy(state->artistName, artist, sizeof(state->artistName));
    state->title[sizeof(state->title) - 1] = 0;
    state->artistName[sizeof(state->artistName) - 1] = 0;
}

/* The user picked a source (pause long press, SD card insert): it keeps the
 * buttons, the volume and the screen, even if the other one plays. The pick
 * stands until the chosen source has no media anymore. */
static void media_pick_source(media_source_t source)
{
    activeSource = source;
    manualSource = 1;
    pickedHasMedia = 0; // the pick stands until the source shows some media
    media_change_volume(volume_get());
}

/* A source takes over the buttons, the volume and the screen when it plays
 * and the active one does not. When both play, only the user decides (no
 * automatic ping-pong). */
static void media_try_takeover(media_source_t source, uint8_t status)
{
    if (manualSource) // the user picked the source
        return;
    if (activeSource == source)
        return;
    if (status != MEDIA_PLAYING) // only a playing source is displayed
        return;
    if (media_active_state()->status == MEDIA_PLAYING) // both play: the user decides
        return;

    activeSource = source;
    media_change_volume(volume_get());
}

/* media_state_t and api_media_update_t are not layout compatible: copy field
 * by field. The zero init keeps the padding byte deterministic. */
static void media_send_local_update(const media_state_t *state)
{
    api_media_update_t update = {0};

    _Static_assert(sizeof(update.title) == sizeof(state->title),
                   "api_media_update_t.title and media_state_t.title size mismatch");
    _Static_assert(sizeof(update.artist) == sizeof(state->artistName),
                   "api_media_update_t.artist and media_state_t.artistName size mismatch");

    update.status = (uint8_t)state->status;
    update.duration = state->duration;
    update.position = state->position;
    ft_memcpy(update.title, state->title, sizeof(update.title));
    ft_memcpy(update.artist, state->artistName, sizeof(update.artist));
    update.title[sizeof(update.title) - 1] = 0;
    update.artist[sizeof(update.artist) - 1] = 0;

    api_uart_media_send_local_update(&update);
}

static void bonus_play_pause(void)
{
    if (bonusState.status == MEDIA_PLAYING)
        bonus_api_send_pause();
    else
        bonus_api_send_play();
}

// Control bonus only
static void media_update_control_from_pc(void)
{
    command_state_t *command = api_uart_get_received_command();

    if (command->status != COMMAND_CONTROL_RECEIVED)
        return;

    if (command->control == SERVER_COMMAND_MEDIA_PAUSE)
        bonus_play_pause();
    if (command->control == SERVER_COMMAND_MEDIA_NEXT)
        bonus_api_send_next();
    if (command->control == SERVER_COMMAND_MEDIA_PREVIOUS)
        bonus_api_send_previous();
    api_uart_clear_received_command();
}

static void media_update_from_pc(void)
{
    command_state_t *command = api_uart_get_received_command();

    if (command->status != COMMAND_MEDIA_UPDATE_RECEIVED)
        return;

    api_media_update_t *data = command->mediaUpdate;

    _Static_assert(sizeof(pcState.title) == sizeof(data->title),
                   "pcState.title and api_media_update_t.title size mismatch");
    _Static_assert(sizeof(pcState.artistName) == sizeof(data->artist),
                   "pcState.artistName and api_media_update_t.artist size mismatch");

    // TODO add Sanitize
    media_fill_state(&pcState, data->status, data->duration, data->position,
                     data->title, data->artist);

    media_try_takeover(MEDIA_SOURCE_PC, data->status);
    if (activeSource == MEDIA_SOURCE_PC)
        media_state_print(&pcState);

    api_uart_clear_received_command();
}

static void media_update_from_bonus(void)
{
    if (!bonus_api_has_received())
        return;

    const bonus_link_frame_t *frame = bonus_api_get_received();

    switch (frame->type)
    {
    case BONUS_FRAME_MUSIC_STATE:
    {
        const bonus_music_state_t *data = &frame->musicState;

        _Static_assert(sizeof(bonusState.title) == sizeof(data->title),
                       "bonusState.title and bonus_music_state_t.title size mismatch");
        _Static_assert(sizeof(bonusState.artistName) == sizeof(data->artist),
                       "bonusState.artistName and bonus_music_state_t.artist size mismatch");

        if (frame->len != sizeof(bonus_music_state_t) || data->status > MEDIA_STOPPED)
            break;
        media_fill_state(&bonusState, data->status, data->duration, data->position,
                         data->title, data->artist);

        media_try_takeover(MEDIA_SOURCE_BONUS, data->status);
        if (activeSource == MEDIA_SOURCE_BONUS)
            media_send_local_update(&bonusState);
        break;
    }
    case BONUS_FRAME_SD_CARD_INSERTED:
        uart_printstr("bonus: SD card inserted\r\n");
        media_pick_source(MEDIA_SOURCE_BONUS);
        break;
    case BONUS_FRAME_SD_CARD_REMOVED:
        uart_printstr("bonus: SD card removed\r\n");
        // the bonus has nothing anymore: the automatic arbitration takes over
        bonusState.status = MEDIA_NO_MEDIA;
        break;
    default:
        break;
    }
    bonus_api_clear_received();
}

void media_update()
{
    media_update_control_from_pc();
    media_update_from_pc();
    media_update_from_bonus();

    if (!manualSource)
        return;
    if (media_active_state()->status != MEDIA_NO_MEDIA)
    {
        pickedHasMedia = 1; // the picked source showed some media
        return;
    }
    if (pickedHasMedia) // its media is gone: the pick is over
        manualSource = 0;
}

void media_pause() {
    if (activeSource == MEDIA_SOURCE_PC)
    {
        api_uart_media_send_pause();
        return;
    }
    bonus_play_pause();
}

void media_next() {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_next();
    else
        bonus_api_send_next();
}

void media_previous() {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_previous();
    else
        bonus_api_send_previous();
}

void media_change_volume(uint8_t volume) {
    if (activeSource == MEDIA_SOURCE_PC)
        api_uart_media_send_volume(volume);
    else
        bonus_api_send_volume(volume);
}

/* The pause long press swaps the sources at any time, so a source can be
 * started even while the other one plays. */
void media_toggle_source() {
    if (activeSource == MEDIA_SOURCE_PC)
        media_pick_source(MEDIA_SOURCE_BONUS);
    else
        media_pick_source(MEDIA_SOURCE_PC);
}

media_state_t const* media_get_state()
{
    return media_active_state();
}

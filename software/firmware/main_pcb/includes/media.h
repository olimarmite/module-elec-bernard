#ifndef MEDIA_H
#define MEDIA_H

#include <stdint.h>

typedef enum
{
    MEDIA_NO_MEDIA,
    MEDIA_PLAYING,
    MEDIA_STOPPED,
}
media_status_t;

typedef enum : uint8_t
{
    MEDIA_SOURCE_PC,
    MEDIA_SOURCE_BONUS,
}
media_source_t;


typedef struct 
{
    media_status_t status;
    uint16_t duration;
    uint16_t position;
    char title[64];
    char artistName[64];
    uint16_t lastUpdateTime;
}
media_state_t;


void media_update();
void media_change_volume(uint8_t volume);
void media_pause();
void media_previous();
void media_next();

media_state_t const* media_get_state();
void	*ft_memcpy(void *dest, const void *src, unsigned int n);

#endif

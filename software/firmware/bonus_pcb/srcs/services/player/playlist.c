#include "playlist.h"

#include "sd.h"
#include "utils.h"

#define PLAYLIST_VERSION 2
#define PLAYLIST_ENTRY_SIZE 128
#define PLAYLIST_FIRST_ENTRY_LBA 1
#define PLAYLIST_ENTRIES_PER_SECTOR (SD_BLOCK_SIZE / PLAYLIST_ENTRY_SIZE)

typedef struct __attribute__((packed))
{
    char magic[8]; // "BRNRDSD1"
    uint16_t version;
    uint16_t trackCount;
    uint32_t sampleRate;
    uint16_t dirSectors;
    uint16_t reserved;
    uint32_t totalSectors;
    uint32_t crc; // CRC-32 of the entries, not checked (KISS)
} playlist_header_t;

static uint8_t block[SD_BLOCK_SIZE];
static uint8_t trackCount;

playlist_error_t playlist_open(void)
{
    const playlist_header_t *header = (const playlist_header_t *)block;

    trackCount = 0;
    if (sd_init() != SD_OK || sd_read_block(0, block) != SD_OK)
    {
        return PLAYLIST_ERROR_SD;
    }
    if (!ft_memeq(header->magic, "BRNRDSD1", sizeof(header->magic))
        || header->version != PLAYLIST_VERSION)
    {
        return PLAYLIST_ERROR_FORMAT;
    }
    trackCount = header->trackCount > 255 ? 255 : header->trackCount; // 252 at most
    return PLAYLIST_OK;
}

uint8_t playlist_count(void)
{
    return trackCount;
}

playlist_error_t playlist_get(uint8_t index, playlist_entry_t *entry)
{
    uint32_t lba = PLAYLIST_FIRST_ENTRY_LBA + index / PLAYLIST_ENTRIES_PER_SECTOR;

    if (index >= trackCount || sd_read_block(lba, block) != SD_OK)
    {
        return PLAYLIST_ERROR_SD;
    }
    ft_memcpy(entry, block + (index % PLAYLIST_ENTRIES_PER_SECTOR) * PLAYLIST_ENTRY_SIZE, sizeof(*entry));
    return PLAYLIST_OK;
}

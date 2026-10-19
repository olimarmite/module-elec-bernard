#ifndef PLAYLIST_H
#define PLAYLIST_H

#include <stdint.h>

/* Directory of the raw card written by bernard sd (software/pc_companion) (format version 2,
 * little endian, see its docstring):
 *   LBA 0: header, LBA 1..63: 128-byte entries (4 per sector),
 *   then the WAV files, PCM 16-bit mono 41 667 Hz. */

#define PLAYLIST_TITLE_LEN 40
#define PLAYLIST_ARTIST_LEN 36
#define PLAYLIST_ALBUM_LEN 32

typedef struct __attribute__((packed))
{
    uint32_t lba;        // first sector of the WAV file
    uint32_t wavSize;
    uint32_t dataOffset; // PCM samples from this byte of the file
    uint32_t dataSize;   // PCM bytes
    uint32_t durationMs;
    char title[PLAYLIST_TITLE_LEN]; // ASCII, NUL padded (not terminated when full)
    char artist[PLAYLIST_ARTIST_LEN];
    char album[PLAYLIST_ALBUM_LEN];
} playlist_entry_t;

typedef enum : uint8_t {
    PLAYLIST_OK = 0,
    PLAYLIST_ERROR_SD = 1,      // card missing or read failed
    PLAYLIST_ERROR_FORMAT = 2,  // not a card from bernard sd (software/pc_companion), version 2
} playlist_error_t;

playlist_error_t playlist_open(void); // SD init + header (blocking)
uint8_t playlist_count(void);         // tracks, 0 until opened
playlist_error_t playlist_get(uint8_t index, playlist_entry_t *entry); // one sector read

#endif

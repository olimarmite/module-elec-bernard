#ifndef SPEAKER_H
#define SPEAKER_H

#include <stdint.h>

/* Speaker protection, step 1: power cap, inside the TAS whatever the source.
 *
 * Dayton ND91-4: 4 ohm, 30 W RMS, in the sealed box rev D, PVDD 10 V.
 * Digital full scale must give at most min(PVDD, sqrt(W * R)) peak:
 *   sqrt(30 * 4) = 10.95 V, PVDD = 10 V  ->  10 V peak
 * even as a full scale square wave (hard clipped music): 10^2 / 4 = 25 W.
 * The TAS analog gain gives 29.5 V peak at full scale for AGAIN 0, in
 * 0.5 dB steps (0x1F = -15.5 dB at most):
 *   40 * log10(29.5 / 10) = 18.8  ->  19 steps = AGAIN 0x13 (-9.5 dB, 9.88 V peak)
 * The digital volume (0x30 = 0 dB, 0.5 dB per step, lower = louder) does the
 * rest: never louder than 0 dB.
 * Other speaker or PVDD: compute again (keep PVDD = the real supply). */

#define SPEAKER_AGAIN 0x13
#define SPEAKER_VOLUME_LOUDEST 0x30 // DIG_VOL 0 dB

// DIG_VOL never louder than the cap (0xFF = mute stays mute)
static inline uint8_t speaker_safe_volume(uint8_t digVol)
{
    return digVol < SPEAKER_VOLUME_LOUDEST ? SPEAKER_VOLUME_LOUDEST : digVol;
}

/* Link volume (0 = mute .. 255 = loudest) to DIG_VOL: 0.5 dB steps from
 * -60 dB (1) to the cap (255), 0 = mute */
#define SPEAKER_VOLUME_RANGE 120 // DIG_VOL steps: 60 dB

static inline uint8_t speaker_volume(uint8_t level)
{
    if (level == 0)
    {
        return 0xFF; // TAS5805M_VOLUME_MUTE
    }
    return SPEAKER_VOLUME_LOUDEST + (uint16_t)(255 - level) * SPEAKER_VOLUME_RANGE / 255;
}

#endif

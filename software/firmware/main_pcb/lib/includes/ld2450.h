#ifndef LD2450_H
#define LD2450_H

#include <stdint.h>

typedef struct {
    int16_t xDistance;
    int16_t yDistance;
    int16_t speed;
    uint16_t distanceResolution;
} ld2450_target_t;

typedef struct {
    ld2450_target_t target1;
    ld2450_target_t target2;
    ld2450_target_t target3;
}  ld2450_frame_t;

typedef struct {
    uint8_t cursor;
    union {
        ld2450_frame_t frame;
        uint8_t frameBytes[sizeof(ld2450_frame_t)];
    };
} ld2450_state_t;


uint8_t ld2450_parse_byte(ld2450_state_t *ld2450State, uint8_t data);
void ld2450_decode_frame(ld2450_frame_t const *raw, ld2450_frame_t *converted);
void ld2450_init();


#endif
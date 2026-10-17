#ifndef MMWAVE_H
# define MMWAVE_H

# include "ld2450.h"

void mmwave_update();
void mmwave_init();
const ld2450_target_t *mmwave_get_closest_target(void);
const ld2450_target_t *mmwave_get_fastest_target(void);
uint8_t mmwave_human_entered(void);
uint8_t mmwave_is_target_moving(void);

#endif
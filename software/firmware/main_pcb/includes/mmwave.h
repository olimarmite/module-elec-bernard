#ifndef MMWAVE_H
# define MMWAVE_H

# include "ld2450.h"

void mmwave_update();
void mmwave_init();
const ld2450_target_t *mmwave_get_closest_target(void);

#endif
#ifndef UTILS_H
#define UTILS_H

#include <stdint.h>

// Writes n in decimal, NUL terminated, at dst (6 bytes max). Returns dst
char *ft_utoa(uint16_t n, char *dst);

#endif

#ifndef UTILS_H
#define UTILS_H

#include <stdint.h>

// Writes n in decimal, NUL terminated, at dst (6 bytes max). Returns dst
char *ft_utoa(uint16_t n, char *dst);
// Writes n as "0x2C", NUL terminated, at dst (5 bytes). Returns dst
char *ft_hex8(uint8_t n, char *dst);
// Copies src (NUL terminated) at dst. Returns the end of dst (its NUL)
char *ft_strcpy_end(char *dst, const char *src);

#endif

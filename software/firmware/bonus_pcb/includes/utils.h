#ifndef UTILS_H
#define UTILS_H

#include <stdint.h>

// Writes n in decimal, NUL terminated, at dst (6 bytes max). Returns dst
char *ft_utoa(uint16_t n, char *dst);
// Writes n as "0x2C", NUL terminated, at dst (5 bytes). Returns dst
char *ft_hex8(uint8_t n, char *dst);
// Copies src (NUL terminated) at dst. Returns the end of dst (its NUL)
char *ft_strcpy_end(char *dst, const char *src);
// Copies n bytes
void ft_memcpy(void *dst, const void *src, uint16_t n);
// 1 if the n bytes are equal
uint8_t ft_memeq(const void *a, const void *b, uint16_t n);
// Copies src up to its NUL or n chars (not terminated: fixed fields), NUL
// terminated at dst. Returns the end of dst (its NUL)
char *ft_strncpy_end(char *dst, const char *src, uint16_t n);
// Length of a NUL terminated string
uint16_t ft_strlen(const char *s);

#endif

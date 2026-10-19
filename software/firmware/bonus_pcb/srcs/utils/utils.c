#include "utils.h"

char *ft_utoa(uint16_t n, char *dst)
{
    char digits[5];
    uint8_t count = 0;

    do
    {
        digits[count++] = '0' + n % 10;
        n /= 10;
    } while (n);

    for (uint8_t i = 0; i < count; i++)
    {
        dst[i] = digits[count - 1 - i];
    }
    dst[count] = '\0';
    return dst;
}

char *ft_hex8(uint8_t n, char *dst)
{
    const char *digits = "0123456789ABCDEF";

    dst[0] = '0';
    dst[1] = 'x';
    dst[2] = digits[n >> 4];
    dst[3] = digits[n & 0x0F];
    dst[4] = '\0';
    return dst;
}

char *ft_strcpy_end(char *dst, const char *src)
{
    while (*src)
    {
        *dst++ = *src++;
    }
    *dst = '\0';
    return dst;
}

void ft_memcpy(void *dst, const void *src, uint16_t n)
{
    uint8_t *d = dst;
    const uint8_t *s = src;

    while (n--)
    {
        *d++ = *s++;
    }
}

uint8_t ft_memeq(const void *a, const void *b, uint16_t n)
{
    const uint8_t *x = a;
    const uint8_t *y = b;

    while (n--)
    {
        if (*x++ != *y++)
        {
            return 0;
        }
    }
    return 1;
}

char *ft_strncpy_end(char *dst, const char *src, uint16_t n)
{
    while (n-- && *src)
    {
        *dst++ = *src++;
    }
    *dst = '\0';
    return dst;
}

uint16_t ft_strlen(const char *s)
{
    uint16_t len = 0;

    while (s[len])
    {
        len++;
    }
    return len;
}

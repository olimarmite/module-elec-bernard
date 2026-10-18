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

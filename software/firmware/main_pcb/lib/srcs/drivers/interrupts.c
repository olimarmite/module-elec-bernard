#include <avr/io.h>

void ft_sei() { SREG |= _BV(7); }
void ft_cli() { SREG &= ~_BV(7); }
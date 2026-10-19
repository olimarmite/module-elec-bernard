#include <stdint.h>
#include "utils.h"

void	*ft_memcpy(void *dest, const void *src, unsigned int n)
{
	uint8_t		i;
	const char	*s;
	char		*d;

	s = src;
	d = dest;
	i = 0;
	if ((dest == NULL && src == NULL))
		return (NULL);
	while (i < n)
	{
		d[i] = s[i];
		i++;
	}
	return (dest);
}

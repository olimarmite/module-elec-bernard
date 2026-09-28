#ifndef API_UART
# define API_UART

void log_error(const char *str);
void log_debug(const char *str);

void api_uart_tick();

#endif
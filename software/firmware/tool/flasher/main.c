/* Bonus board flasher: a firmware for the main board that only relays the
 * bonus board's bootloader to the PC. Driven by the PC companion
 * (software/pc_companion): `bernard flash bonus` flashes it on the main,
 * flashes the bonus through it, then flashes the main's own firmware back.
 *
 * J10: USART1 <-> bonus USART0, PD4 -> R31 (470R) -> bonus ~RESET (10k
 * pull-up on the bonus). PC on USART0 (CH340). 250000 baud on both, exact at
 * 16 MHz, and Urboot on the bonus follows (autobaud).
 *
 * Waits for a command from the PC:
 *   'f'  resets the bonus into Urboot (1 s window), answers "BONUS FLASH",
 *        then forwards USART0 <-> USART1 until 1.5 s without a byte from
 *        the PC, answers "BONUS FLASH done" and waits again
 *   'c'  forwards both ways for good (bonus console), until the main resets
 */

#include <avr/io.h>
#include <stdint.h>

#define BAUD 250000
#define UBRR (F_CPU / 16 / BAUD - 1)

#define BONUS_RESET_PIN PD4
#define BONUS_RESET_PULSE 2       // ms, the ATmega needs 2.5 us
#define BONUS_BOOT_WAIT 100       // ms: bonus reset time-out (65 ms) + margin
#define BONUS_SYNC_WAIT 20        // ms after the autobaud sync
#define BRIDGE_IDLE_TIMEOUT 1500  // ms of silence from the PC once started
#define BRIDGE_NO_START_TIMEOUT 3000 // ms to wait for avrdude

// Timer1 free running at F_CPU / 1024: 64 us per tick, wraps after 4.19 s
#define MS_TO_TICKS(ms) ((uint16_t)((uint32_t)(ms) * 125 / 8))

static void timer_init(void)
{
    TCCR1A = 0;
    TCCR1B = (1 << CS12) | (1 << CS10);
}

static uint16_t ticks_since(uint16_t start)
{
    return TCNT1 - start;
}


static void uart_init(void)
{
    UBRR0H = (uint8_t)(UBRR >> 8);
    UBRR0L = (uint8_t)UBRR;
    UCSR0B = (1 << RXEN0) | (1 << TXEN0);
    UCSR0C = (1 << UCSZ00) | (1 << UCSZ01); // 8N1

    UBRR1H = (uint8_t)(UBRR >> 8);
    UBRR1L = (uint8_t)UBRR;
    UCSR1B = (1 << RXEN1) | (1 << TXEN1);
    UCSR1C = (1 << UCSZ10) | (1 << UCSZ11); // 8N1
}

static uint8_t pc_has_data(void)    { return UCSR0A & (1 << RXC0); }
static uint8_t bonus_has_data(void) { return UCSR1A & (1 << RXC1); }

static void pc_tx(uint8_t data)
{
    while (!(UCSR0A & (1 << UDRE0)))
        ;
    UDR0 = data;
}

static void bonus_tx(uint8_t data)
{
    while (!(UCSR1A & (1 << UDRE1)))
        ;
    UDR1 = data;
}

static void pc_print(const char *str)
{
    while (*str)
    {
        pc_tx(*str++);
    }
}


// Bytes from the bonus board dropped meanwhile (the app's last ones, a sync reply)
static void bonus_wait(uint16_t ms)
{
    uint16_t start = TCNT1;
    while (ticks_since(start) < MS_TO_TICKS(ms))
    {
        if (bonus_has_data())
        {
            (void)UDR1;
        }
    }
}

// Low, then released (input, no pull-up): the bonus board keeps its own pull-up
static void bonus_reset(void)
{
    PORTD &= ~(1 << BONUS_RESET_PIN);
    DDRD |= (1 << BONUS_RESET_PIN);
    bonus_wait(BONUS_RESET_PULSE);
    DDRD &= ~(1 << BONUS_RESET_PIN);
}


static void flash_bridge(void)
{
    // Reset before avrdude starts: it sends its GET_SYNC (0x30 0x20) only once,
    // then only 0x20 0x20, which make the bootloader leave for the app
    bonus_reset();
    bonus_wait(BONUS_BOOT_WAIT);
    // Urboot's autobaud measures the rate on a first 0x30 and does not answer
    // it; the 0x20 after it stays as a pending command byte. That is the state
    // avrdude expects after a reset, and its syncs are answered at once (each
    // missed one costs it 64-256 ms of the 1 s window)
    bonus_tx(0x30);
    bonus_tx(0x20);
    bonus_wait(BONUS_SYNC_WAIT);
    pc_print("BONUS FLASH\n\r");

    uint8_t started = 0;
    uint16_t lastByteTime = TCNT1; // from the PC

    while (1)
    {
        if (pc_has_data())
        {
            bonus_tx(UDR0);
            lastByteTime = TCNT1;
            started = 1;
        }
        if (bonus_has_data())
        {
            pc_tx(UDR1); // not a sign of activity: the bonus app may talk on its own
        }
        if (ticks_since(lastByteTime) > MS_TO_TICKS(started ? BRIDGE_IDLE_TIMEOUT : BRIDGE_NO_START_TIMEOUT))
        {
            break;
        }
    }
    pc_print(started ? "BONUS FLASH done\n\r" : "BONUS FLASH timeout\n\r");
}

static void console_bridge(void)
{
    pc_print("BONUS CONSOLE\n\r");
    while (1)
    {
        if (pc_has_data())
        {
            bonus_tx(UDR0);
        }
        if (bonus_has_data())
        {
            pc_tx(UDR1);
        }
    }
}


int main(void)
{
    timer_init();
    uart_init();
    pc_print("FLASHER READY\n\r");

    while (1)
    {
        if (bonus_has_data())
        {
            (void)UDR1; // the bonus app talks to nobody here
        }
        if (!pc_has_data())
        {
            continue;
        }
        switch (UDR0)
        {
        case 'f':
            flash_bridge();
            break;
        case 'c':
            console_bridge();
            break;
        }
    }
}

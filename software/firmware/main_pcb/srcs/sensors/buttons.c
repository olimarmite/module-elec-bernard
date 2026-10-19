#include "buttons.h"
#include "deltatime.h"
#include "time.h"


# define SHORT_PRESS_DELAY_REACTION 1
# define LONG_PRESS_DELAY_REACTION 750

# define BUTTON_PREV_MASK _BV(0)
# define BUTTON_PAUSE_MASK _BV(1)

typedef enum {
    BUTTON_UP,
    BUTTON_DOWN_ONCE,
    BUTTON_DOWN,
    BUTTON_UP_ONCE,
} button_status_t;

typedef struct 
{
    uint16_t prevEventTime;
    button_status_t buttonStatus;
} button_state_t;

struct buttons_state
{
    button_state_t prevButtonState;
    button_state_t nextButtonState;
    button_state_t pauseButtonState;
    button_state_t headButtonState;
} state;


//set next, prev and pause on input and activate pull up on them
void buttons_init(){
    DDRE |= (0 << DDE7) | (0 << DDE6) | (0 << DDE5);
    PORTE |= (1 << PE7) | (0 << PE6) | (0 << PE5);

    DDRJ |=  (0 << DDJ7);
    PORTJ |=  (0 << PJ7);


    state.nextButtonState.buttonStatus = BUTTON_UP;
    state.nextButtonState.prevEventTime = 0;

    state.prevButtonState.buttonStatus = BUTTON_UP;
    state.prevButtonState.prevEventTime = 0;

    state.pauseButtonState.buttonStatus = BUTTON_UP;
    state.pauseButtonState.prevEventTime = 0;

    
    state.headButtonState.buttonStatus = BUTTON_UP;
    state.headButtonState.prevEventTime = 0;
}

void button_update_state(button_state_t *buttonState,  uint8_t newIsDown)
{
    if (newIsDown == 0)
    {
        // UP
        switch (buttonState->buttonStatus) {
        case BUTTON_UP:
            //Already up
            break;
        case BUTTON_DOWN_ONCE:
            buttonState->buttonStatus = BUTTON_UP_ONCE;
            buttonState->prevEventTime = millis();
            break;
        case BUTTON_DOWN:
            buttonState->buttonStatus = BUTTON_UP_ONCE;
            break;
        case BUTTON_UP_ONCE:
            buttonState->buttonStatus = BUTTON_UP;
            break;
        }
    }
    else {
        // DOWN
        switch (buttonState->buttonStatus) {
        case BUTTON_UP:
            buttonState->buttonStatus = BUTTON_DOWN_ONCE;
            buttonState->prevEventTime = millis();
            break;
        case BUTTON_DOWN_ONCE:
            buttonState->buttonStatus = BUTTON_DOWN;
            break;
        case BUTTON_DOWN:
            //Already down
            break;
        case BUTTON_UP_ONCE:
            buttonState->buttonStatus = BUTTON_DOWN;
            break;
        }
    }
}

static uint8_t _is_button_long_pressed(button_state_t *buttonState)
{
    if (buttonState->buttonStatus == BUTTON_UP_ONCE)
    {
        if (millis_since(buttonState->prevEventTime) > LONG_PRESS_DELAY_REACTION)
        {
            return 1;
        }
    }
    return 0;
}

static uint8_t _is_button_short_pressed(button_state_t *buttonState)
{
    if (buttonState->buttonStatus == BUTTON_UP_ONCE)
    {
        // uart_print_nbr(millis_since(buttonState->prevEventTime) );
        if (millis_since(buttonState->prevEventTime) < LONG_PRESS_DELAY_REACTION)
        {
            return 1;
        }
    }
    return 0;
}

static uint8_t _is_button_down(button_state_t *buttonState)
{
    return (buttonState->buttonStatus == BUTTON_DOWN || buttonState->buttonStatus == BUTTON_DOWN_ONCE);
}

static uint8_t _is_button_down_once(button_state_t *buttonState)
{
    return (buttonState->buttonStatus == BUTTON_DOWN_ONCE);
}

button_state_t *get_button_state_by_id(button_id_t buttonId)
{
    switch (buttonId) {
        case BUTTON_ID_PREV:
            return (&state.prevButtonState);
            break;
        case BUTTON_ID_NEXT:
            return (&state.nextButtonState);
            break;
        case BUTTON_ID_PAUSE:
            return (&state.pauseButtonState);
            break;
        case BUTTON_ID_HEAD:
            return (&state.headButtonState);
            break;
    }
    return 0;
}

uint8_t is_button_is_down(button_id_t buttonId)
{
    button_state_t *buttonState = get_button_state_by_id(buttonId);
    return _is_button_down(buttonState);
}

uint8_t is_button_is_down_once(button_id_t buttonId)
{
    button_state_t *buttonState = get_button_state_by_id(buttonId);
    return _is_button_down_once(buttonState);
}

uint8_t is_button_long_pressed(button_id_t buttonId)
{
    button_state_t *buttonState = get_button_state_by_id(buttonId);
    return _is_button_long_pressed(buttonState);
}


uint8_t is_button_short_pressed(button_id_t buttonId)
{
    button_state_t *buttonState = get_button_state_by_id(buttonId);
    return _is_button_short_pressed(buttonState);
}

//check if one of the tree (prev, next,pause) is pushed and call associated fnct
// must put a delay on press !!!
uint8_t buttons_update(){
    uint8_t button_pressed = 0;
    button_update_state(&state.prevButtonState, !(PINE & (1 << PE5)));
    button_update_state(&state.nextButtonState, !(PINE & (1 << PE6)));
    button_update_state(&state.pauseButtonState, !(PINE & (1 << PE7)));
    button_update_state(&state.headButtonState, (PINJ & (1 << PJ7)));
    return button_pressed;
}

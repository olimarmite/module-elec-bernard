#include "deltatime.h"
#include "uart.h"
#include "max7219.h"
#include "spi.h"

#include <stdint.h>
#include <util/delay.h>

uint8_t matrixAnimation[3][2][8] = {
          {
            
                {
                    0b10000001,
                    0b01000010,
                    0b00100100,
                    0b00011000,
                    0b00011000,
                    0b00100100,
                    0b01000010,
                    0b10000001},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
          {
            
                {
                    0b00000000,
                    0b00000000,
                    0b00000000,
                    0b11111111,
                    0b11111111,
                    0b00000000,
                    0b00000000,
                    0b00000000},
                  {
                    0b11111111,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b10000001,
                    0b11111111},
                },
        {
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                {
                    0b00000000,
                    0b00111100,
                    0b01011010,
                    0b01100110,
                    0b01100110,
                    0b01011010,
                    0b00111100,
                    0b00000000,
                },
                  
            }
        };



typedef struct {
    uint16_t animationTick;
    uint8_t keyframeId;
} eyes_state_t;


eyes_state_t eyesState = (eyes_state_t){0, 0};


typedef struct
{
    uint16_t duration;
    uint8_t *frame;
} keyframe_t;



keyframe_t frames[] = {{
    1000,
    matrixAnimation[0][0],
},
{
    1000,
    matrixAnimation[1][0],
},
{
    1000,
    matrixAnimation[0][0],
},
{
    1000,
    matrixAnimation[1][0],
},
{
    1000,
    matrixAnimation[0][0],
},
{
    1000,
    matrixAnimation[2][0],
}
};


void eyes_animate()
{
    eyesState.animationTick += deltaTime_get();
    if ((eyesState.animationTick)  > frames[eyesState.keyframeId].duration)
    {
        eyesState.animationTick = 0;
        eyesState.keyframeId = (eyesState.keyframeId + 1 ) % (sizeof(frames)/sizeof(frames[0]));   
        update_multi_matrix(frames[eyesState.keyframeId].frame, 2, sizeof(matrixAnimation[0][0]));        
    }

    
    
    // update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));        
    // update_multi_matrix(matrixAnimation[1][0], 2, sizeof(matrixAnimation[0][0]));
    // update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));
    // update_multi_matrix(matrixAnimation[1][0], 2, sizeof(matrixAnimation[0][0]));
    // update_multi_matrix(matrixAnimation[0][0], 2, sizeof(matrixAnimation[0][0]));
    // update_multi_matrix(matrixAnimation[2][0], 2, sizeof(matrixAnimation[0][0]));
}
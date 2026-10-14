#include "behaviour.h"
#include "time.h"

void change_happyness(int8_t changeValue){
    if (changeValue < 0)
    {
        if (behaviourState.happyness + changeValue > behaviourState.happyness)
            behaviourState.happyness = 0;
        else
            behaviourState.happyness += changeValue;
    }
    else
    {
        if (behaviourState.happyness + changeValue < behaviourState.happyness)
            behaviourState.Happyness = 255;
        else
            behaviourState.happyness += changeValue;
    }
}

void stimulate(){

}


//check if bernard can be stimulated again
uint8_t ask_stimulation(){
    behaviourState.lastFun = millis();//set last stimulation for long term
    if(behaviourState.readyForNewStimulation)//check if can be stimulated again
    { 
        behaviourState.LastStimulationTime = millis();//start timer for new stimulation
        behaviourState.readyForNewStimulation = NO;//bernard is now not ready to be stimulated again
        return YES;//can be stimulated
    }
    return NO;//can not
}

void behaviour_update(){
    if (millis_since(behaviourState.LastStimulationTime) > 10000)// make bernard able to be stimulated again 10sec after last stumulation
        behaviourState.readyForNewStimulation = YES;
    if (millis_since(behaviourState.lastFun) > 60000)//after 1min without stimulation, B is slowly geting bored
        change_happyness(-1);


    switch (behaviourState.happyness)
    {
    case behaviourState.happyness < 10:
        ;//is very sad;
        break;
    case behaviourState.happyness:
        ;//is sad
        break;
    case behaviourState.happyness:
        ;//is ok
        break;
    case behaviourState.happyness:
        ;//is hapy
        break;
    case behaviourState.happyness:
        ;//VERY HAPi
        break;
    }

}

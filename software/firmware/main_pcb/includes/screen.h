#ifndef SCREEN_H
#define SCREEN_H

#include <avr/io.h>
#include <util/delay.h>
#include "spi.h"

#define DC PJ4//PB4
#define ResetScreen PJ5//PB5
#define CS2 PJ6//PB6

//SSD1322 command in the right order to launch
//some command don't need data

#define CommandLock 0xFD //Verrouillage/déverrouillage des commandes
#define lock 0x12
#define unlock 0x16

#define DisplayOff 0xAE //Éteint l'affichage

#define DisplayClock 0xB3 //Fréquence de l'oscillateur
#define clockValue 0x50// can change based on refresh wanted

#define MuxRatio 0xCA //Définit le nombre de lignes multiplexées
#define screenHeight 0x3F //(64)

#define DisplayOffset 0xA2 //Décalage vertical
#define offset 0x00 // no offset

#define DisplayStartLine 0xA1 //Définit la ligne de départ
#define startLine 0x00// start at 00

#define Remap 0xA0 // Configure mapping donnee/pixel 

#define FunctionSelection 0xAB //Change VDD
#define internalVDD 0x1//inertnal vdd regulator

#define DisplayEnhancement 0xB4 //default 

#define ContrastCurrent 0xC1 // luminosite
#define brightness 0x7F //milieu

#define MasterCurrent 0xC7 //courant global
#define currentDivider 0x7 //mid reduction

#define ColumnAdress 0x15 // set start and end adress on column
#define columnStart 0x0
#define columnEnd 0x77//max is 240 lenght, must use remap to adapt

#define RowAdress 0x75//same but colomn
#define rowStart 0x0
#define rowEnd 0x3F//max is 256

#define DisplayOn 0xAF //Allume l'affichage

#define WriteRam 0x5C //fill buffer

void screen_init();
void actualise_screen();
void ssd1322_send_command_data(uint8_t command, uint8_t data);

#endif
#ifndef SCREEN_H
#define SCREEN_H

#include <avr/io.h>
#include <util/delay.h>
#include "spi.h"

#define DC PJ4//PB4
#define ResetScreen PJ5//PB5
#define CS2 PJ3//PB6

// #define ScreenLenght 64
// #define screenHeight 256

//SSD1322 command in the right order to launch
//some command don't need data

#define CommandLock 0xFD //Verrouillage/déverrouillage des commandes
#define lock 0x16
#define unlock 0x12

#define DisplayOff 0xAE //Éteint l'affichage

#define DisplayClock 0xB3 //Fréquence de l'oscillateur
#define clockValue 0x50// can change based on refresh wanted

#define MuxRatio 0xCA //Définit le nombre de lignes multiplexées
#define displayLine 0x3F //(64)40

#define DisplayOffset 0xA2 //Décalage vertical
#define offset 0x00 // no offset

#define DisplayStartLine 0xA1 //Définit la ligne de départ
#define startLine 0x00// start at 00

#define Remap 0xA0 // Configure mapping donnee/pixel 
#define columnAdressYes_NibbleNo 0x2
#define columnAdressNo_NibbleYes 0x4
#define columnAdressNo_NibbleNo 0x0
#define columnAdressYes_NibbleYes 0x6
#define A5enable 0x20
#define upDown 0x16
#define dualCom 0x11

#define VDDSelect 0xAB //Change VDD
#define internalVDD 0x1//inertnal vdd regulator

#define DisplayEnhancement 0xB4 //default 
#define externalVSL 0xA0
#define lowGSQuality 0xFD

#define ContrastCurrent 0xC1 // luminosite
#define brightness 0x50//0x7F //milieu 00 to FF

#define MasterCurrent 0xC7 //courant global
#define currentDivider 0x0F //no changes

#define ColumnAdress 0x15 // set start and end adress on column
#define columnStart 0x1C
#define columnEnd 0x5B//0x77//max is 240 lenght, must use remap to adapt

#define RowAdress 0x75//same but colomn
#define rowStart 0x0
#define rowEnd 0x3F//0x3F//max is 256

#define DisplayOn 0xAF //Allume l'affichage

#define WriteRam 0x5C //fill buffer


void ssd1322_send_command(uint8_t command);
void ssd1322_send_data(uint8_t data);
void ssd1322_send_command_data(uint8_t command, uint8_t data);

void ssd1322_init();
void screen_init();
void actualise_screen();
void ssd1322_send_command_data(uint8_t command, uint8_t data);

#endif
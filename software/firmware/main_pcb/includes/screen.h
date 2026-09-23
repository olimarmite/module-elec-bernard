#ifndef SCREEN_H
#define SCREEN_H

#include <avr/io.h>
#include <util/delay.h>
#include "spi.h"

#define DC PB4
#define ResetScreen PB5
#define CS2 PB6

//SSD1322 command in the right order to launch
//some command don't need data

#define CommandLock 0xFD //Verrouillage/déverrouillage des commandes
#define lock 0x1b
#define unlock 0x0b

#define DiplayOff 0xAE //Éteint l'affichage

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

#define DisplayEnhancement 0xB4 //

#define ContrastCurrent 0xC1 // luminosite

#define MasterCurrent 0xC7 //courant global

#define DiplayOn 0xAF //Allume l'affichage


//screen setting


void screen_init()
void actualise_screen();
void ssd1322_send_command_data(uint8_t command, uint8_t data);



#endif
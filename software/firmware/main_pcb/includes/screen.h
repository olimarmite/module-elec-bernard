#ifndef SCREEN_H
#define SCREEN_H

#include "spi.h"

#define DC PB4
#define ResetScreen PB5
#define CS2 PB6

//SSD1322 command


#define CommandLock 0xFD //Verrouillage/déverrouillage des commandes
#define DiplayOff 0xAE //Éteint l'affichage
#define DisplayClock 0xB3 //Fréquence de l'oscillateur
#define MuxRatio 0xCA //Définit le nombre de lignes multiplexées
#define DiplayOn 0xAF //Allume l'affichage

#define DisplayOffset 0xA2 //Décalage vertical
#define DisplayStartLine 0xA1 //Définit la ligne de départ
#define Remap 0xA0 // Configure mapping donnee/pixel 
#define FunctionSelection 0xAB //Change VDD
#define DisplayEnhancement 0xB4 //
#define ContrastCurrent 0xC1 // luminosite
#define MasterCurrent 0xC7 //courant global

void screen_init()
void actualise_screen();

#endif
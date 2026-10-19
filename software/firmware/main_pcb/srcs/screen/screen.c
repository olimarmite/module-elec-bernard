#include "screen.h"
#include "ssd1322.h"
#include "font.h"
#include "utils.h"
#include "media.h"

void screen_init(){
    //seting output for D/C, reset and CS2 respectively
    DDRB |= (1 << DC) | (1 << ResetScreen) | (1 << CS2);

}

void screen_print_char(const uint8_t ch, uint8_t XOffset, uint8_t YOffset){

    uint8_t realCh = ch - 0x20;
    ssd1322_send_command(ColumnAdress);

    // //CS = 0
    // PORTB &= ~(1 << CS2);
    // //D/C = 1
    // PORTB |= (1 << DC);
    ssd1322_send_data(XOffset); //8 de large
    ssd1322_send_data(XOffset + 1); //8 de large

    ssd1322_send_command(RowAdress);

    // //CS = 0
    // PORTB &= ~(1 << CS2);
    // //D/C = 1
    // PORTB |= (1 << DC);
    ssd1322_send_data(YOffset);//8 de haut
    ssd1322_send_data(YOffset + 15);//8 de haut

    const uint8_t *bitmap = font[realCh];

    ssd1322_send_command(WriteRam);

        //CS = 0
    PORTB &= ~(1 << CS2);
    //D/C = 1
    PORTB |= (1 << DC);
    for(uint8_t row = 0; row < 16; row ++)
    {
        for(uint8_t column = 0; column < 8; column += 2)
        {
            uint8_t pixel = bitmap[row] >> (8 - (column + 2));
            pixel &= 3;

            pixel |= ((pixel & 2)  << 6) | ((pixel & 2)  << 5) | ((pixel & 2)  << 4) | ((pixel & 2)  << 3);
            pixel |= ((pixel & 1)  << 3) | ((pixel & 1)  << 2) | ((pixel & 1)  << 1);
            ssd1322_send_char(pixel);
        }
    }
    // set CS to 1;
    PORTB |= (1 << CS2);
}

void screen_putstr(const char *str, uint8_t XOffset, uint8_t YOffset){

    for (uint8_t i = 0; str[i] && i < columnEnd; i ++){
        screen_print_char(str[i], XOffset, YOffset);
        XOffset +=2;
    }
}

//return 1 if two string are different 0 if the same
uint8_t ft_strcmp(const char *str1, const char *str2){
    uint8_t i = 0;
    while(str1[i] && str2[i])
    {
        if (str1[i] != str2[i])
            return (1);
        i ++;
    }
    if (str1[i] == str2[i])
        return (0);
    return (1);
}

uint8_t ft_strlen(const char *str){
    uint8_t i = 0;
    while(str && str[i])
        i ++;
    return (i);
}

void actualise_artist(const char *artist){
    char printArtist[64];
    uint8_t artistNameLenght = ft_strlen(artist);

    ft_memcpy(printArtist, artist, artistNameLenght + 1);
    if(artistNameLenght > MaxCharArtist)
    {
        printArtist[MaxCharArtist] = 0;
        printArtist[MaxCharArtist - 1] = '.';    
        printArtist[MaxCharArtist - 2] = '.';    
        printArtist[MaxCharArtist - 3] = '.';    
    }
    screen_putstr("                              ", LineStart, Line1);
    screen_putstr(printArtist, LineStart, Line1);
    // screen_putstr(artist, LineStart, Line1);
}

void actualise_duration(const uint16_t duration){
    char time[6];
    uint8_t minute = duration / 60;
    uint8_t seconde = duration % 60;

    time[0] = '0' + minute / 10;
    time[1] = '0' + minute % 10;
    time[2] = ':';
    time[3] = '0' + seconde / 10;
    time[4] = '0' + seconde % 10;
    time[5] = '\0';

    screen_putstr("|__________________|", XOffsetDurationBar, Line3);
    screen_putstr(time, XOffsetDuration, Line3);

} 

void actualise_title(const char *title){
    char printTitle[64];
    uint8_t titleLenght = ft_strlen(title);

    ft_memcpy(printTitle, title, titleLenght + 1);
    if(titleLenght > MaxCharTitle)
    {
        printTitle[MaxCharTitle] = 0;
        printTitle[MaxCharTitle - 1] = '.';    
        printTitle[MaxCharTitle - 2] = '.';    
        printTitle[MaxCharTitle - 3] = '.';    
    }

    screen_putstr("                                ", LineStart, Line2);
    screen_putstr(printTitle, LineStart, Line2);
}


void actualise_position(uint16_t position){
    char time[6];
    uint8_t minute = position / 60;
    uint8_t seconde = position % 60;

    time[0] = '0' + minute / 10;
    time[1] = '0' + minute % 10;
    time[2] = ':';
    time[3] = '0' + seconde / 10;
    time[4] = '0' + seconde % 10;
    time[5] = '\0';

    screen_putstr(time, LineStart, Line3);
}

void progress_bar(uint16_t position, uint16_t duration){
    static uint16_t last_position;
    if(duration == 0)
        return;
    uint32_t progress_value = position * 18 / duration;

    if(position < last_position)
        screen_putstr("|__________________|", XOffsetDurationBar, Line3);
    
    for(uint8_t i = 0; i < progress_value && i < 18; i ++)
        screen_print_char(Progress, XOffsetDurationBar + 2 + (i * 2), Line3);
    last_position = position;
}

void actualise_screen(){
    media_state_t *state = media_get_state();
    static char prev_title[64];
    static char prev_artist[64];
    static uint16_t prev_duration;
    static uint16_t prev_position;
    static media_status_t prev_media_status;

    if(ft_strcmp(prev_title, state->title))
    {
        actualise_title(state->title);
        ft_memcpy(prev_title, state->title, ft_strlen(state->title) + 1);
        // actualise_duration(state->duration);

    }
    if(prev_duration != state->duration)
    {
        actualise_duration(state->duration);
        prev_duration = state->duration;
    }
    if(ft_strcmp(prev_artist, state->artistName))
    {
        actualise_artist(state->artistName);
        ft_memcpy(prev_artist, state->artistName, ft_strlen(state->artistName) + 1);
    }
    if(prev_position != state->position)
    {
        actualise_position(state->position);
        progress_bar(state->position, state->duration);
        prev_position = state->position;
    }
    if(prev_media_status != state->status)
    {
        prev_media_status = state->status;
        if (state->status == MEDIA_PLAYING)
            screen_print_char(Play, XOffsetPlayPause, Line1);
        if (state->status == MEDIA_STOPPED)
            screen_print_char(Pause, XOffsetPlayPause, Line1);
    }
}

# Config

CPU_FREQUENCY=16000000
MMCU=atmega2560
PROGRAMMER=wiring # wiring for atmega328p with Arduino bootloader

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB1

#--------

CC=avr-gcc
CFLAGS=-Wall -Wextra
CPPFLAGS=-MMD -Os -mmcu=$(MMCU)
LDFLAGS=-Wall -mmcu=$(MMCU)
# LDLIBS=-nostdlib

COPY=avr-objcopy

BUILD_DIR=build/
OBJ_DIR=$(BUILD_DIR)objs/
INC=-I includes/

SRCS_DIR=./srcs/
SRCS=./srcs/main.c
SRCS+=./srcs/lib/spi/spi.c
SRCS+=./srcs/lib/spi/max7219.c
SRCS+=./srcs/eyes/eyes.c
SRCS+=./srcs/lib/uart/uart.c
SRCS+=./srcs/lib/buttons/buttons.c
SRCS+=./srcs/lib/adc/adc.c
SRCS+=./srcs/lib/usart_spim/sk9822.c
SRCS+=./srcs/lib/usart_spim/spim.c
SRCS+=./srcs/lib/colors/shaders/led_strip_shader.c
SRCS+=./srcs/lib/time/time.c
SRCS+=./srcs/lib/time/deltatime.c
SRCS+=./srcs/lib/interrupts/interrupts.c
SRCS+=./srcs/api_uart/api_uart.c



ARTIFACTS_DIR=$(BUILD_DIR)artifacts/
NAME_BIN=$(ARTIFACTS_DIR)main.bin

#--------


RM=rm -rf
MKDIR=mkdir -p

CPPFLAGS+=$(INC)
CPPFLAGS += -D F_CPU=$(CPU_FREQUENCY)UL

NAME_HEX=$(NAME_BIN:%.bin=%.hex)
OBJS=$(SRCS:$(SRCS_DIR)%.c=$(OBJ_DIR)%.o)

all: hex

$(OBJ_DIR)%.o: $(SRCS_DIR)%.c
	$(MKDIR) $(@D)
	$(CC) -c $(CFLAGS) $(CPPFLAGS) -o $@ $<


$(NAME_BIN): $(OBJS)
	$(MKDIR) $(@D)
	$(CC) $(LDFLAGS) $(LDLIBS) $^ -o $@

%.hex: %.bin
	avr-objcopy -O ihex $< $@

hex: $(NAME_HEX)

clean:
	$(RM) $(BUILD_DIR) $(NAME_HEX) $(NAME_BIN)

re: clean all

flash: $(NAME_HEX)
	avrdude -c $(PROGRAMMER) -p $(MMCU) -b $(UPLOAD_BAUDS) -P $(UPLOAD_DEVICE) -U flash:w:$(NAME_HEX):i -D

.PHONY: all re clean hex flash

# .SECONDARY: $(BINS)

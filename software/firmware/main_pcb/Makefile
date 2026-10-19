# Config

CPU_FREQUENCY=16000000
MMCU=atmega2560
PROGRAMMER=wiring # wiring for atmega328p with Arduino bootloader

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB0

#--------

CC=avr-gcc
CFLAGS=-Wall -Wextra
CPPFLAGS=-MMD -mmcu=$(MMCU)
LDFLAGS=-Wall -mmcu=$(MMCU)
# LDLIBS=-nostdlib

COPY=avr-objcopy

BUILD_DIR=build/
OBJ_DIR=$(BUILD_DIR)objs/

INC=-I includes/

SRCS_DIR=./srcs/
SRCS=./srcs/main.c
SRCS+=./srcs/sensors/buttons.c
SRCS+=./srcs/sensors/volume.c
SRCS+=./srcs/sensors/mmwave.c
SRCS+=./srcs/sensors/heat.c
SRCS+=./srcs/sensors/light.c
SRCS+=./srcs/services/api/api_uart.c
SRCS+=./srcs/services/api/bonus_api.c
SRCS+=./srcs/services/media/media.c
SRCS+=./srcs/actuators/eyes/eyes.c
SRCS+=./srcs/actuators/eyes/eyes_animations.c
SRCS+=./srcs/actuators/led_strip_shader.c
SRCS+=./srcs/actuators/head_leds/head_led.c
SRCS+=./srcs/utils/deltatime.c
SRCS+=./srcs/logic/expressions.c
SRCS+=./srcs/logic/behaviour.c
SRCS+=./srcs/logic/behaviour/behaviour_proximity.c
SRCS+=./srcs/screen/ssd1322.c
SRCS+=./srcs/screen/screen.c


LIB_DIR=lib/
LIB_SRCS_DIR=$(LIB_DIR)srcs/
INC+=-I $(LIB_DIR)/includes/ 

LIB_SRCS=drivers/adc.c
LIB_SRCS+=drivers/spi.c
LIB_SRCS+=drivers/uart.c
LIB_SRCS+=drivers/spim.c
LIB_SRCS+=drivers/time.c
LIB_SRCS+=drivers/interrupts.c
LIB_SRCS+=devices/max7219.c
LIB_SRCS+=devices/ld2450.c
LIB_SRCS+=devices/bonus_link.c
LIB_SRCS+=devices/sk9822.c
LIB_SRCS+=utils/utils.c


ARTIFACTS_DIR=$(BUILD_DIR)artifacts/
NAME_BIN=$(ARTIFACTS_DIR)main.bin

#--------


RM=rm -rf
MKDIR=mkdir -p

CPPFLAGS+=$(INC)
CPPFLAGS += -D F_CPU=$(CPU_FREQUENCY)UL

NAME_HEX=$(NAME_BIN:%.bin=%.hex)
OBJS=$(SRCS:$(SRCS_DIR)%.c=$(OBJ_DIR)%.o)
OBJS+=$(LIB_SRCS:%.c=$(OBJ_DIR)lib/%.o)

all: hex

$(OBJ_DIR)lib/%.o: $(LIB_SRCS_DIR)%.c
	$(MKDIR) $(@D)
	$(CC) -c $(CFLAGS) $(CPPFLAGS) -o $@ $<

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

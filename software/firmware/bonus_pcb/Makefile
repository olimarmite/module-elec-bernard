# Config

CPU_FREQUENCY=16000000
MMCU=atmega1284p
PROGRAMMER=urclock # urclock for atmega1284p with MightyCore bootloader (Urboot)

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB0 # flash: USB-serial adapter on J1
MAIN_DEVICE=/dev/ttyUSB0   # flash-main: the main board's USB, bonus on its J10

#--------

CC=avr-gcc
CFLAGS=-Wall -Wextra -Os
CPPFLAGS=-MMD -mmcu=$(MMCU)
LDFLAGS=-Wall -mmcu=$(MMCU)

COPY=avr-objcopy

BUILD_DIR=build/
OBJ_DIR=$(BUILD_DIR)objs/

INC=-I includes/

SRCS_DIR=./srcs/
SRCS=./srcs/main.c
SRCS+=./srcs/services/link/link.c
SRCS+=./srcs/services/player/playlist.c
SRCS+=./srcs/services/player/player.c
SRCS+=./srcs/services/media/media.c
SRCS+=./srcs/utils/utils.c


LIB_DIR=lib/
LIB_SRCS_DIR=$(LIB_DIR)srcs/
INC+=-I $(LIB_DIR)includes/

LIB_SRCS=drivers/uart.c
LIB_SRCS+=drivers/time.c
LIB_SRCS+=drivers/i2c.c
LIB_SRCS+=drivers/i2s.c
LIB_SRCS+=drivers/spi.c
LIB_SRCS+=devices/tas5805m.c
LIB_SRCS+=devices/sd.c


ARTIFACTS_DIR=$(BUILD_DIR)artifacts/
NAME_BIN=$(ARTIFACTS_DIR)main.bin

BERNARD=uv run --project ../../pc_companion bernard # PC companion (software/pc_companion)

#--------


RM=rm -rf
MKDIR=mkdir -p

CPPFLAGS+=$(INC)
CPPFLAGS += -D F_CPU=$(CPU_FREQUENCY)UL

# make re I2S_PROBE=1 ...: builds the I2S logic analyser (lib/srcs/drivers/i2s.c)
ifeq ($(I2S_PROBE),1)
CPPFLAGS += -D I2S_PROBE
endif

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
	$(COPY) -O ihex -R .eeprom $< $@

hex: $(NAME_HEX)

size: $(NAME_BIN)
	avr-size $(NAME_BIN)

clean:
	$(RM) $(BUILD_DIR) $(NAME_HEX) $(NAME_BIN)

re: clean all

# Direct: USB-serial adapter on J1 (DTR resets the board into Urboot)
flash: $(NAME_HEX)
	avrdude -c $(PROGRAMMER) -p $(MMCU) -b $(UPLOAD_BAUDS) -P $(UPLOAD_DEVICE) -x nometadata -D -U flash:w:$(NAME_HEX):i

# Through the main board (bonus on its J10): puts the flasher on the main,
# flashes this firmware, puts main_pcb back (bernard flash bonus)
flash-main: $(NAME_HEX)
	$(BERNARD) --port $(MAIN_DEVICE) flash bonus --hex $(abspath $(NAME_HEX))

.PHONY: all re clean hex size flash flash-main

-include $(OBJS:.o=.d)

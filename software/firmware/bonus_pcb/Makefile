# Config

CPU_FREQUENCY=16000000
MMCU=atmega1284p
PROGRAMMER=urclock # urclock for atmega1284p with MightyCore bootloader (Urboot)

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB5

I2S_UBRR=5 # 5 -> fs 41.667kHz (works). 6 -> 35.714kHz: needs FS_MODE=6
TONE_HZ=440 # test tone, 0 = silence
FS_MODE=0 # TAS rate detection: 0 auto, else forced (6 = 32k, 8 = 44.1k, 9 = 48k). UBRR 6 + FS_MODE 6 plays
SWEEP=0 # 1 = 100Hz..8kHz, 2s per step (ignores TONE_HZ)
VOLUME=0x40 # DIG_VOL raw: 0x40 = -8dB, 0x36 = -3dB (loudest allowed), 0.5dB per step

#--------

CC=avr-gcc
CFLAGS=-std=gnu11 -Wall -Wextra -Wstrict-prototypes -Wmissing-prototypes -ffunction-sections -fdata-sections
CPPFLAGS=-MMD -MP -Os -mmcu=$(MMCU)
LDFLAGS=-Wall -mmcu=$(MMCU) -Wl,--gc-sections
# LDLIBS=-nostdlib

COPY=avr-objcopy

BUILD_DIR=build/
OBJ_DIR=$(BUILD_DIR)objs/
INC=-I includes/

SRCS_DIR=./srcs/
SRCS=./srcs/main.c
SRCS+=./srcs/board/board.c
SRCS+=./srcs/i2c/i2c.c
SRCS+=./srcs/uart/uart.c
SRCS+=./srcs/tas5805m/tas5805m.c
SRCS+=./srcs/i2s/i2s.c
SRCS+=./srcs/i2s/i2s_probe.c
SRCS+=./srcs/tone/tone.c


ARTIFACTS_DIR=$(BUILD_DIR)artifacts/
NAME_BIN=$(ARTIFACTS_DIR)main.bin

#--------


RM=rm -rf
MKDIR=mkdir -p

CPPFLAGS+=$(INC)
CPPFLAGS += -D F_CPU=$(CPU_FREQUENCY)UL
CPPFLAGS += -D I2S_UBRR=$(I2S_UBRR)
CPPFLAGS += -D TONE_HZ=$(TONE_HZ) -D TAS_VOLUME_INIT=$(VOLUME) -D SWEEP=$(SWEEP) -D TAS_FS_MODE=$(FS_MODE)

NAME_HEX=$(NAME_BIN:%.bin=%.hex)
OBJS=$(SRCS:$(SRCS_DIR)%.c=$(OBJ_DIR)%.o)

all: hex size

$(OBJ_DIR)%.o: $(SRCS_DIR)%.c
	$(MKDIR) $(@D)
	$(CC) -c $(CFLAGS) $(CPPFLAGS) -o $@ $<


$(NAME_BIN): $(OBJS)
	$(MKDIR) $(@D)
	$(CC) $(LDFLAGS) $(LDLIBS) $^ -o $@

%.hex: %.bin
	avr-objcopy -O ihex -R .eeprom $< $@

hex: $(NAME_HEX)

size: $(NAME_BIN)
	avr-size $(NAME_BIN)

# Count ISR cycles by hand from this listing
disasm: $(NAME_BIN)
	avr-objdump -d $(NAME_BIN) | awk '/<__vector_29>:/,/reti/'

# Virtual bench: real firmware on simavr + fake TAS5805M (see sim/tas_sim.c)
SIMAVR=$(shell nix build nixpkgs#simavr --no-link --print-out-paths 2>/dev/null)
SIM_SECONDS=0.6

sim: $(NAME_BIN)
	$(CC:avr-gcc=gcc) -O2 -Wall -Wextra -I$(SIMAVR)/include/simavr sim/tas_sim.c \
		-L$(SIMAVR)/lib -Wl,-rpath,$(SIMAVR)/lib -lsimavr -lelf -o $(BUILD_DIR)tas_sim
	$(BUILD_DIR)tas_sim $(NAME_BIN) $(SIM_SECONDS)
	python3 sim/probe_model.py

clean:
	$(RM) $(BUILD_DIR) $(NAME_HEX) $(NAME_BIN)

re:
	$(MAKE) clean
	$(MAKE) all

flash: $(NAME_HEX)
	avrdude -c $(PROGRAMMER) -p $(MMCU) -b $(UPLOAD_BAUDS) -P $(UPLOAD_DEVICE) -x nometadata -D -U flash:w:$(NAME_HEX):i

.PHONY: all re clean hex size disasm flash sim

-include $(OBJS:.o=.d)

# .SECONDARY: $(BINS)

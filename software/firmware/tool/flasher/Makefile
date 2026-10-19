# Main board firmware that relays the bonus board's bootloader (see main.c)
#
#   make flash                       put the flasher on the main board
#
# Used by the PC companion (software/pc_companion): `bernard flash bonus`
# builds and flashes it, flashes the bonus through it, puts main_pcb back;
# `bernard console bonus` talks to the bonus through it.

CPU_FREQUENCY=16000000
MMCU=atmega2560
PROGRAMMER=wiring

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB0

#--------

CC=avr-gcc
CFLAGS=-Wall -Wextra -Os -mmcu=$(MMCU) -D F_CPU=$(CPU_FREQUENCY)UL

BUILD_DIR=build/
NAME_BIN=$(BUILD_DIR)flasher.bin
NAME_HEX=$(BUILD_DIR)flasher.hex

all: $(NAME_HEX)

$(NAME_BIN): main.c
	mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) $< -o $@

$(NAME_HEX): $(NAME_BIN)
	avr-objcopy -O ihex $< $@

flash: $(NAME_HEX)
	avrdude -c $(PROGRAMMER) -p $(MMCU) -b $(UPLOAD_BAUDS) -P $(UPLOAD_DEVICE) -U flash:w:$(NAME_HEX):i -D

clean:
	rm -rf $(BUILD_DIR)

re: clean all

.PHONY: all flash clean re

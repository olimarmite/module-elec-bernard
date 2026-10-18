# Main board firmware that relays the bonus board's bootloader (see main.c)
#
#   make flash                       put the flasher on the main board
#   make bonus HEX=../../bonus_pcb/build/artifacts/main.hex
#                                    flash the bonus board through it
#   make console                     bonus console through the main: type 'c'
#                                    once picocom is open (Ctrl-A Ctrl-X quits)
#
# Then flash the main's own firmware back (main_pcb: make flash).

CPU_FREQUENCY=16000000
MMCU=atmega2560
PROGRAMMER=wiring

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB0

HEX=../../bonus_pcb/build/artifacts/main.hex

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

bonus:
	uv run -q --script flash_bonus.py $(HEX) --port $(UPLOAD_DEVICE)

console:
	picocom -b 250000 $(UPLOAD_DEVICE)

clean:
	rm -rf $(BUILD_DIR)

re: clean all

.PHONY: all flash bonus console clean re

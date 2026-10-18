# Makefile for the TAS5805M ATmega1284P bring-up firmware.
#
# Build:
#   make                      # builds build/firmware.hex
# Flash (edit PROGRAMMER/PORT for your hardware, or override on the
# command line, e.g. `make flash PROGRAMMER=usbasp`):
#   make flash
#
# F_CPU must match your actual crystal/resonator.

MCU        ?= atmega1284p
F_CPU      ?= 16000000UL
PROGRAMMER ?= arduino
PORT       ?= /dev/ttyUSB0
BAUD       ?= 115200

SRC_DIR    := src
INC_DIR    := include
BUILD_DIR  := build

SOURCES    := $(wildcard $(SRC_DIR)/*.c)
OBJECTS    := $(patsubst $(SRC_DIR)/%.c,$(BUILD_DIR)/%.o,$(SOURCES))
DEPS       := $(OBJECTS:.o=.d)

CC         := avr-gcc
OBJCOPY    := avr-objcopy
SIZE       := avr-size

CFLAGS     := -mmcu=$(MCU) -DF_CPU=$(F_CPU) -I$(INC_DIR) \
              -Os -std=gnu11 -Wall -Wextra \
              -ffunction-sections -fdata-sections \
              -MMD -MP
LDFLAGS    := -mmcu=$(MCU) -Wl,--gc-sections

TARGET     := $(BUILD_DIR)/firmware

.PHONY: all clean flash size

all: $(TARGET).hex size

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/%.o: $(SRC_DIR)/%.c | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c $< -o $@

$(TARGET).elf: $(OBJECTS)
	$(CC) $(LDFLAGS) $(OBJECTS) -o $@

$(TARGET).hex: $(TARGET).elf
	$(OBJCOPY) -O ihex -R .eeprom $< $@

size: $(TARGET).elf
	$(SIZE) --mcu=$(MCU) --format=avr $(TARGET).elf

flash: $(TARGET).hex
	avrdude -c $(PROGRAMMER) -p $(MCU) -P $(PORT) -b $(BAUD) -U flash:w:$(TARGET).hex:i

clean:
	rm -rf $(BUILD_DIR)

-include $(DEPS)

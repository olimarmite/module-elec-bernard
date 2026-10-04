# Config

CPU_FREQUENCY=16000000
MMCU=atmega1284p
PROGRAMMER=urclock # urclock for atmega1284p with MightyCore bootloader (Urboot)

UPLOAD_BAUDS=115200
UPLOAD_DEVICE=/dev/ttyUSB5

I2S_UBRR=5 # 5 -> fs 41.667kHz (works). 6 -> 35.714kHz: needs FS_MODE=6
# Speaker profile: power cap (analog gain + loudest digital volume) and DSP high-pass, all in the TAS.
# The cap is computed from the speaker and the supply: digital full scale is set to
#   min(PVDD, sqrt(SPK_WATTS * SPK_OHMS))
# i.e. what the supply can swing, and never more than the voltage that gives the speaker's rated
# power even as a full scale square wave (worst case, hard clipped music). The TAS analog gain
# (0 = 29.5V peak at full scale, 0.5dB steps, max -15.5dB) does it, the digital volume does the rest.
#   small3w: 4 ohm / 3W test speaker
#   nd91:    Dayton ND91-4, 4 ohm / 30W RMS, Fs 74Hz, Xmax 4.6mm, 85.6dB @2.83V/1m.
#            High-pass 60Hz 2nd order: computed from its Thiele-Small parameters (Re 4.3, Bl 4.59,
#            Mms 4.8g, Cms 0.96mm/N, Qms 4.24), free air, full scale sine at max volume at PVDD 10V
#            (9.88Vpk): worst cone excursion 3.57mm = 78% of Xmax (80Hz: 2.74mm = 60%).
#            Do not go lower in free air (50Hz: 90%). Without filter: 8.8mm at 20Hz.
# Check what a profile gives with: make profile SPEAKER=... PVDD=...
SPEAKER=nd91
PVDD=10 # volts on J4
ifeq ($(strip $(SPEAKER)),nd91)
SPK_OHMS=4
SPK_WATTS=30
# Thiele-Small (Dayton datasheet), for the loudness table: Re, Le, Bl, Mms, Cms, Qms, Xmax (SI units)
SPK_TS=--re 4.3 --le 0.83e-3 --bl 4.59 --mms 4.8e-3 --cms 0.96e-3 --qms 4.24 --xmax 4.6e-3
HPF_HZ=60 # see above
HPF_ORDER=2
LPF_HZ=17000 # top of its usable range (65Hz - 17kHz)
else
SPK_OHMS=4
SPK_WATTS=3
SPK_TS=
HPF_HZ=150
HPF_ORDER=4
LPF_HZ=0
endif

# cap in 0.5dB steps below 29.5V: ceil(40 * log10(29.5 / full_scale))
CAP_STEPS=$(shell awk 'BEGIN { fs = sqrt($(strip $(SPK_WATTS)) * $(strip $(SPK_OHMS))); \
	if ($(strip $(PVDD)) < fs) fs = $(strip $(PVDD)); \
	s = 40 * log(29.5 / fs) / log(10); n = int(s); if (n < s) n++; if (n < 0) n = 0; print n }')
AGAIN=$(shell awk 'BEGIN { n = $(CAP_STEPS); printf "0x%02X", (n > 31 ? 31 : n) }')
VOLUME_LOUDEST=$(shell awk 'BEGIN { n = $(CAP_STEPS); printf "0x%02X", 48 + (n > 31 ? n - 31 : 0) }')

# ND91-4 without high-pass (flat EQ test, HPF_HZ=0): bass excursion is then only limited by the
# volume. At PVDD 10V, -8dB keeps a full scale 20Hz sine at 3.5mm (76% of Xmax), 0dB would be 8.8mm.
ifeq ($(strip $(SPEAKER))$(strip $(HPF_HZ)),nd910)
VOLUME_LOUDEST=0x40
endif

SOURCE=stream # stream = audio from the PC (tools/stream.py), tone = test tone
STREAM_FORMAT=ulaw # ulaw = 8-bit mu-law (500kbaud ok), s16 = 16-bit raw (needs UART_BAUD=1000000, not a CP2102)
UART_BAUD=500000 # console + stream. Bootloader flashing stays at UPLOAD_BAUDS
TONE_HZ=440 # test tone (SOURCE=tone), 0 = silence
FS_MODE=0 # TAS rate detection: 0 auto, else forced (6 = 32k, 8 = 44.1k, 9 = 48k). UBRR 6 + FS_MODE 6 plays
SWEEP=0 # 1 = 100Hz..8kHz, 2s per step (ignores TONE_HZ)
VOLUME=0x40 # DIG_VOL raw at boot: 0x30 = 0dB, 0.5dB per step (0x40 = -8dB), never louder than the profile cap (build error), see make profile

#--------

CC=avr-gcc
CFLAGS=-std=gnu11 -Wall -Wextra -Wstrict-prototypes -Wmissing-prototypes -ffunction-sections -fdata-sections
CPPFLAGS=-MMD -MP -Os -mmcu=$(MMCU)
LDFLAGS=-Wall -mmcu=$(MMCU) -Wl,--gc-sections
LDLIBS=-lm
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
SRCS+=./srcs/stream/stream.c


ARTIFACTS_DIR=$(BUILD_DIR)artifacts/
GEN_DIR=$(BUILD_DIR)gen/
LOUDNESS_H=$(GEN_DIR)loudness.h

# Loudness: bass shelf (corner LOUDNESS_HZ) whose gain follows the volume, up to LOUDNESS_DB,
# keeping the cone under 80% of Xmax. Table computed at build time from the speaker profile.
LOUDNESS_HZ=150
LOUDNESS_DB=8
NAME_BIN=$(ARTIFACTS_DIR)main.bin

#--------


RM=rm -rf
MKDIR=mkdir -p

CPPFLAGS+=$(INC) -I $(GEN_DIR)
CPPFLAGS += -D F_CPU=$(CPU_FREQUENCY)UL
CPPFLAGS += -D I2S_UBRR=$(I2S_UBRR)
CPPFLAGS += -D STREAM_ULAW=$(if $(filter ulaw,$(strip $(STREAM_FORMAT))),1,0)
CPPFLAGS += -D AUDIO_STREAM=$(if $(filter stream,$(strip $(SOURCE))),1,0) -D UART_BAUD=$(strip $(UART_BAUD))UL
CPPFLAGS += -D TAS_AGAIN_INIT=$(strip $(AGAIN)) -D TAS_VOLUME_LOUDEST=$(strip $(VOLUME_LOUDEST)) -D TAS_HPF_HZ=$(strip $(HPF_HZ)) -D TAS_HPF_ORDER=$(strip $(HPF_ORDER)) -D TAS_LPF_HZ=$(strip $(LPF_HZ))
CPPFLAGS += -D TONE_HZ=$(TONE_HZ) -D TAS_VOLUME_INIT=$(VOLUME) -D SWEEP=$(SWEEP) -D TAS_FS_MODE=$(FS_MODE)

NAME_HEX=$(NAME_BIN:%.bin=%.hex)
OBJS=$(SRCS:$(SRCS_DIR)%.c=$(OBJ_DIR)%.o)

all: hex size

# Always regenerated (cheap): it depends on Makefile variables, not on files
$(LOUDNESS_H): FORCE
	$(MKDIR) $(@D)
	python3 tools/gen_loudness.py --out $@.tmp --rate $(shell awk 'BEGIN { printf "%.4f", $(CPU_FREQUENCY) / (64 * ($(strip $(I2S_UBRR)) + 1)) }') \
		--fs-vpk $(shell awk 'BEGIN { n = $(CAP_STEPS); if (n > 31) n = 31; printf "%.4f", 29.5 * 10 ^ (-n / 40) }') \
		--hpf $(strip $(HPF_HZ)) --hpf-order $(strip $(HPF_ORDER)) --lpf $(strip $(LPF_HZ)) \
		--shelf $(strip $(LOUDNESS_HZ)) --max-db $(strip $(LOUDNESS_DB)) $(SPK_TS)
	cmp -s $@.tmp $@ && rm $@.tmp || mv $@.tmp $@

$(OBJ_DIR)%.o: $(SRCS_DIR)%.c | $(LOUDNESS_H)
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

# Print the speaker protection a build would get
profile:
	@awk 'BEGIN { n = $(CAP_STEPS); fs = 29.5 * 10 ^ (-n / 40); r = $(strip $(SPK_OHMS)); \
		printf "SPEAKER=$(strip $(SPEAKER)) PVDD=$(strip $(PVDD))V: AGAIN=$(AGAIN) VOLUME_LOUDEST=$(VOLUME_LOUDEST) HPF=$(strip $(HPF_HZ))Hz order $(strip $(HPF_ORDER)) LPF=$(strip $(LPF_HZ))Hz\n"; \
		printf "  full scale %.2fV peak: sine %.1fW, square %.1fW into %g ohm (speaker %gW)\n", fs, fs * fs / (2 * r), fs * fs / r, r, $(strip $(SPK_WATTS)) }'

# Count ISR cycles by hand from this listing
disasm: $(NAME_BIN)
	avr-objdump -d $(NAME_BIN) | awk '/<__vector_29>:/,/reti/'

# Virtual bench: real firmware on simavr + fake TAS5805M (see sim/tas_sim.c).
# Each bench builds its own firmware config in its own dir, the main build is untouched.
SIMAVR=$(shell nix build nixpkgs#simavr --no-link --print-out-paths 2>/dev/null)
SIM_SECONDS=0.6
SIM_BIN=$(BUILD_DIR)tas_sim

$(SIM_BIN): sim/tas_sim.c
	$(MKDIR) $(@D)
	gcc -O2 -Wall -Wextra -I$(SIMAVR)/include/simavr $< -L$(SIMAVR)/lib -Wl,-rpath,$(SIMAVR)/lib -lsimavr -lelf -lm -o $@

sim: $(SIM_BIN)
	$(MAKE) BUILD_DIR=build/sim-tone/ SOURCE=tone hex
	HPF_HZ=$(strip $(HPF_HZ)) HPF_ORDER=$(strip $(HPF_ORDER)) LPF_HZ=$(strip $(LPF_HZ)) AGAIN=$(strip $(AGAIN)) \
		LOUDNESS_DB_EXPECT=$$(python3 sim/loudness_expect.py build/sim-tone/gen/loudness.h $(strip $(VOLUME))) \
		$(SIM_BIN) build/sim-tone/artifacts/main.bin $(SIM_SECONDS)
	python3 sim/probe_model.py

# PVDD cut at 30% and restored at 60% of a 40s simulated run (~1 min)
sim-pvdd: $(SIM_BIN)
	$(MAKE) BUILD_DIR=build/sim-tone/ SOURCE=tone hex
	AGAIN=$(AGAIN) $(SIM_BIN) build/sim-tone/artifacts/main.bin 40 pvdd-cut

# DC fault injected on the speaker output at 30% of a 25s run: must latch off, never re-armed
sim-fault: $(SIM_BIN)
	$(MAKE) BUILD_DIR=build/sim-tone/ SOURCE=tone hex
	AGAIN=$(AGAIN) $(SIM_BIN) build/sim-tone/artifacts/main.bin 25 dc-fault

# The bench plays the PC: sends a sample pattern over UART0 RX on the board's flow messages.
# Both formats: mu-law @500kbaud (default) and s16 @1Mbaud.
sim-stream: $(SIM_BIN)
	$(MAKE) BUILD_DIR=build/sim-stream/ SOURCE=stream STREAM_FORMAT=ulaw UART_BAUD=500000 hex
	VOLUME_LOUDEST=$(VOLUME_LOUDEST) AGAIN=$(AGAIN) $(SIM_BIN) build/sim-stream/artifacts/main.bin 12 stream
	$(MAKE) BUILD_DIR=build/sim-stream-s16/ SOURCE=stream STREAM_FORMAT=s16 UART_BAUD=1000000 hex
	AGAIN=$(AGAIN) $(SIM_BIN) build/sim-stream-s16/artifacts/main.bin 12 stream-s16

clean:
	$(RM) $(BUILD_DIR) $(NAME_HEX) $(NAME_BIN)

re:
	$(MAKE) clean
	$(MAKE) all

flash: $(NAME_HEX)
	avrdude -c $(PROGRAMMER) -p $(MMCU) -b $(UPLOAD_BAUDS) -P $(UPLOAD_DEVICE) -x nometadata -D -U flash:w:$(NAME_HEX):i

FORCE:

.PHONY: all re clean hex size disasm profile flash FORCE sim sim-pvdd sim-stream sim-fault

-include $(OBJS:.o=.d)

# .SECONDARY: $(BINS)

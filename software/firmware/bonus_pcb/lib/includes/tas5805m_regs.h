#ifndef TAS5805M_REGS_H
#define TAS5805M_REGS_H

/* TAS5805M control port, book 0 / page 0 unless noted. Checked against TI
 * SLASEH5D section 7.6 (tas5805m.pdf, in git f1d9ad5). */

#define TAS5805M_REG_PAGE 0x00
#define TAS5805M_REG_BOOK 0x7F

#define TAS5805M_REG_RESET_CTRL 0x01
#define TAS5805M_REG_DEVICE_CTRL_1 0x02
#define TAS5805M_REG_DEVICE_CTRL_2 0x03 // reset 0x10
#define TAS5805M_REG_SIG_CH_CTRL 0x28
#define TAS5805M_REG_CLOCK_DET_CTRL 0x29
#define TAS5805M_REG_SDOUT_SEL 0x30
#define TAS5805M_REG_SAP_CTRL1 0x33
#define TAS5805M_REG_SAP_CTRL2 0x34
#define TAS5805M_REG_FS_MON 0x37 // [3:0] detected rate: 0 error, 6 32k, 9 48k, 0xB 96k
#define TAS5805M_REG_CLKDET_STATUS 0x39
#define TAS5805M_REG_DIG_VOL 0x4C // reset 0x30
#define TAS5805M_REG_ANA_CTRL 0x53
#define TAS5805M_REG_AGAIN 0x54
#define TAS5805M_REG_ADR_PIN_CTRL 0x60
#define TAS5805M_REG_ADR_PIN_CONFIG 0x61
#define TAS5805M_REG_DIE_ID 0x67      // reset 0x00
#define TAS5805M_REG_POWER_STATE 0x68 // TAS5805M_STATE_*
#define TAS5805M_REG_AUTOMUTE_STATE 0x69 // bits 0, 1: channel muted (input seen as zero)
#define TAS5805M_REG_CHAN_FAULT 0x70
#define TAS5805M_REG_GLOBAL_FAULT1 0x71
#define TAS5805M_REG_GLOBAL_FAULT2 0x72
#define TAS5805M_REG_OT_WARNING 0x73
#define TAS5805M_REG_FAULT_CLEAR 0x78

// RESET_CTRL: bit 4 DSP, bit 0 control registers (self clearing)
#define TAS5805M_RESET_ALL 0x11

// DEVICE_CTRL_1 bit 2: PBTL (both bridges in parallel, mono)
#define TAS5805M_PBTL (1 << 2)

// DEVICE_CTRL_2 [1:0] and POWER_STATE. A plain state value also clears DIS_DSP (bit 4): DSP on
#define TAS5805M_STATE_DEEP_SLEEP 0x00
#define TAS5805M_STATE_SLEEP 0x01
#define TAS5805M_STATE_HIZ 0x02
#define TAS5805M_STATE_PLAY 0x03

// SAP_CTRL1: [5:4] format (11 left justified), [1:0] word length (00 16 bits)
#define TAS5805M_SAP_LJ_16 (0x3 << 4)

// ADR pin used as FAULTZ output (active low) after the address is strapped
#define TAS5805M_ADR_AS_FAULTZ 0x0B
#define TAS5805M_ADR_OE 0x01

// DIG_VOL: 0.5 dB steps, 0x00 = +24 dB, 0x30 = 0 dB, 0xFF = mute. Lower = louder
#define TAS5805M_VOLUME_MUTE 0xFF

// AGAIN [4:0]: 0.5 dB steps, 0x00 = 0 dB (29.5 V peak at full scale), 0x1F = -15.5 dB
#define TAS5805M_AGAIN_MIN 0x1F

// CLKDET_STATUS
#define TAS5805M_CLKDET_FS_ERR (1 << 0)
#define TAS5805M_CLKDET_BCK_INVALID (1 << 1)
#define TAS5805M_CLKDET_BCK_MISSING (1 << 2)
#define TAS5805M_CLKDET_PLL_LOCKED (1 << 3)

// GLOBAL_FAULT1
#define TAS5805M_FAULT1_PVDD_UV (1 << 0)
#define TAS5805M_FAULT1_PVDD_OV (1 << 1)
#define TAS5805M_FAULT1_CLK (1 << 2)

// GLOBAL_FAULT2 bit 0: over temperature shutdown. OT_WARNING bit 2: > 135 C
#define TAS5805M_FAULT2_OTSD (1 << 0)
#define TAS5805M_OT_WARNING_OTW (1 << 2)

// FAULT_CLEAR bit 7: clear the analog faults
#define TAS5805M_ANALOG_FAULT_CLEAR 0x80

/* DSP EQ biquads (not in the datasheet, from TI PurePath Console exports in
 * sonocotta/esp32-tas5805m-dac, proven by the previous firmware): book 0xAA,
 * page 0x24, BQ1 at 0x18, 20 bytes each: b0 b1 b2 -a1 -a2, Q5.27, MSB first */
#define TAS5805M_BOOK_EQ 0xAA
#define TAS5805M_PAGE_EQ 0x24
#define TAS5805M_EQ_BQ1_ADDR 0x18
#define TAS5805M_BQ_BYTES 20

#endif

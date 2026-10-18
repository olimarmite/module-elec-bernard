#ifndef TAS5805M_REGS_H
#define TAS5805M_REGS_H

/* TAS5805M control port, Book 0 / Page 0 unless noted.
 * Addresses and bit fields checked against TI SLASEH5D (tas5805m.pdf in
 * this directory), section 7.6. */

#define TAS5805M_ADDR_4K7  0x2C // ADR: 4.7k to DVDD (Table 7-5)
#define TAS5805M_ADDR_15K  0x2D // ADR: 15k to DVDD (value of R6 on the PCB)

#define TAS5805M_REG_PAGE           0x00
#define TAS5805M_REG_BOOK           0x7F

#define TAS5805M_REG_RESET_CTRL     0x01
#define TAS5805M_REG_DEVICE_CTRL_1  0x02
#define TAS5805M_REG_DEVICE_CTRL_2  0x03
#define TAS5805M_REG_SIG_CH_CTRL    0x28
#define TAS5805M_REG_CLOCK_DET_CTRL 0x29
#define TAS5805M_REG_SDOUT_SEL      0x30
#define TAS5805M_REG_SAP_CTRL1      0x33
#define TAS5805M_REG_SAP_CTRL2      0x34
#define TAS5805M_REG_SAP_CTRL3      0x35
#define TAS5805M_REG_FS_MON         0x37
#define TAS5805M_REG_BCK_MON        0x38
#define TAS5805M_REG_CLKDET_STATUS  0x39
#define TAS5805M_REG_DIG_VOL_CTRL   0x4C
#define TAS5805M_REG_ANA_CTRL       0x53
#define TAS5805M_REG_AGAIN          0x54
#define TAS5805M_REG_ADR_PIN_CTRL   0x60
#define TAS5805M_REG_ADR_PIN_CONFIG 0x61
#define TAS5805M_REG_DIE_ID         0x67
#define TAS5805M_REG_POWER_STATE    0x68
#define TAS5805M_REG_AUTOMUTE_STATE 0x69
#define TAS5805M_REG_CHAN_FAULT     0x70
#define TAS5805M_REG_GLOBAL_FAULT1  0x71
#define TAS5805M_REG_GLOBAL_FAULT2  0x72
#define TAS5805M_REG_OT_WARNING     0x73
#define TAS5805M_REG_FAULT_CLEAR    0x78

/* RESET_CTRL: bit4 reset DSP modules, bit0 reset control registers (self-clearing) */
#define TAS5805M_RESET_ALL          0x11

/* DEVICE_CTRL_1: bit2 DAMP_PBTL */
#define TAS5805M_DEVICE_CTRL_1_PBTL (1 << 2)

/* DEVICE_CTRL_2: [1:0] CTRL_STATE, bit3 MUTE, bit4 DIS_DSP (reset = 0x10).
 * Writing a plain state value clears DIS_DSP, i.e. enables the DSP. */
#define TAS5805M_STATE_DEEP_SLEEP   0x00
#define TAS5805M_STATE_SLEEP        0x01
#define TAS5805M_STATE_HIZ          0x02
#define TAS5805M_STATE_PLAY         0x03
#define TAS5805M_STATE_MASK         0x03
#define TAS5805M_MUTE_BIT           (1 << 3)
#define TAS5805M_DIS_DSP_BIT        (1 << 4)

/* SAP_CTRL1: [5:4] DATA_FORMAT (00 I2S, 01 TDM, 10 RTJ, 11 LTJ), [1:0] WORD_LENGTH */
#define TAS5805M_SAP_FMT_I2S        (0x0 << 4)
#define TAS5805M_SAP_FMT_LJ         (0x3 << 4)
#define TAS5805M_SAP_WLEN_16        0x0

/* ADR_PIN_CONFIG 0x0B = ADR as FAULTZ output, ADR_PIN_CTRL bit0 = output enable */
#define TAS5805M_ADR_AS_FAULTZ      0x0B
#define TAS5805M_ADR_OE             0x01

/* DIG_VOL_CTRL: 0.5dB steps, 0x00 = +24dB, 0x30 = 0dB, 0xFF = mute. Lower = louder. */
#define TAS5805M_VOLUME_0DB         0x30
#define TAS5805M_VOLUME_MUTE        0xFF

/* SIG_CH_CTRL: [7:4] BCK ratio (0011 = 32fs), [3:0] FS_MODE (0 = auto detect,
 * 0110 32k, 1000 44.1k, 1001 48k, 1010 88.2k, 1011 96k) */
#define TAS5805M_BCK_RATIO_32FS     (0x3 << 4)
#define TAS5805M_FS_MODE_AUTO       0x0

/* CLOCK_DET_CTRL bit4: ignore FS error (still reported in CLKDET_STATUS) */
#define TAS5805M_DIS_DET_FS         (1 << 4)

/* FS_MON [3:0] detected rate: 0000 error, 0110 32k, 1001 48k, 1011 96k, others reserved.
 * FS_MON [5:4] + BCK_MON [7:0] = detected BCK per frame (expect 32). */
#define TAS5805M_FS_MON_FS_MASK     0x0F

/* CLKDET_STATUS */
#define TAS5805M_CLKDET_FS_ERR      (1 << 0)
#define TAS5805M_CLKDET_BCK_INVALID (1 << 1)
#define TAS5805M_CLKDET_BCK_MISSING (1 << 2)
#define TAS5805M_CLKDET_PLL_LOCKED  (1 << 3)
#define TAS5805M_CLKDET_PLL_OVER    (1 << 4)
#define TAS5805M_CLKDET_BCK_RANGE   (1 << 5)

/* GLOBAL_FAULT1 */
#define TAS5805M_FAULT1_CLK         (1 << 2)
#define TAS5805M_FAULT1_PVDD_OV     (1 << 1)
#define TAS5805M_FAULT1_PVDD_UV     (1 << 0)

/* AGAIN [4:0]: analog gain, 0.5dB steps. 0x00 = 0dB = 29.5V peak at digital
 * full scale (whatever PVDD is, PVDD only clips), 0x1F = -15.5dB */
#define TAS5805M_AGAIN_MIN          0x1F

/* GLOBAL_FAULT2 bit0: over temperature shutdown. OT_WARNING bit2: >135C warning */
#define TAS5805M_FAULT2_OTSD        (1 << 0)
#define TAS5805M_OT_WARNING_OTW     (1 << 2)

/* DSP coefficient memory (not in the datasheet, from TI PurePath Console
 * exports in the sonocotta/esp32-tas5805m-dac repo): EQ biquads, 5 words
 * of 4 bytes each, BQ1 left at book 0xAA page 0x24 offset 0x18. */
#define TAS5805M_BOOK_EQ            0xAA
#define TAS5805M_PAGE_EQ_BQ1        0x24
#define TAS5805M_EQ_BQ1_ADDR        0x18
#define TAS5805M_BQ_BYTES           20

/* FAULT_CLEAR bit7 = clear analog faults */
#define TAS5805M_ANALOG_FAULT_CLEAR 0x80

#endif

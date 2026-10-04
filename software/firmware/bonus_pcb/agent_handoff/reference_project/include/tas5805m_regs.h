/*
 * tas5805m_regs.h - TAS5805M control-port register map (Book 0 / Page 0
 * unless noted). Addresses taken from the TI datasheet
 * (https://www.ti.com/lit/ds/symlink/tas5805m.pdf) and cross-checked
 * against the sonocotta/esp32-tas5805m-dac reference driver
 * (https://github.com/sonocotta/esp32-tas5805m-dac), which was also
 * the source for the known-good minimal startup register sequence
 * used in tas5805m.c.
 *
 * NOTE on SAP_CTRL1 (0x33): the automated fetch of the datasheet used
 * to write this library was truncated before the full bit-level
 * register map (section 8) was reached, so the exact bit encodings
 * for TAS5805M_SAP_CTRL1_FMT_LJ / TAS5805M_SAP_CTRL1_WLEN_16 below are
 * based on the register layout that is standard across TI's TAS58xx/
 * TAS57xx "SAP" (Serial Audio Port) family rather than a page/line
 * citation from this exact chip's datasheet. If audio comes out
 * distorted rather than silent/absent, this is the first thing to
 * double-check against the full datasheet's register map table.
 */
#ifndef TAS5805M_REGS_H
#define TAS5805M_REGS_H

#define TAS5805M_REG_PAGE              0x00
#define TAS5805M_REG_BOOK              0x7F

#define TAS5805M_REG_RESET_CTRL        0x01
#define TAS5805M_REG_DEVICE_CTRL_1     0x02
#define TAS5805M_REG_DEVICE_CTRL_2     0x03
#define TAS5805M_REG_SIG_CH_CTRL       0x28
#define TAS5805M_REG_CLOCK_DET_CTRL    0x29
#define TAS5805M_REG_SDOUT_SEL         0x30
#define TAS5805M_REG_I2S_CTRL          0x31
#define TAS5805M_REG_SAP_CTRL1         0x33
#define TAS5805M_REG_SAP_CTRL2         0x34
#define TAS5805M_REG_SAP_CTRL3         0x35
#define TAS5805M_REG_FS_MON            0x37
#define TAS5805M_REG_BCK_MON           0x38
#define TAS5805M_REG_CLKDET_STATUS     0x39
#define TAS5805M_REG_DIG_VOL_CTRL      0x4C
#define TAS5805M_REG_DIG_VOL_CTRL2     0x4E
#define TAS5805M_REG_DIG_VOL_CTRL3     0x4F
#define TAS5805M_REG_AUTO_MUTE_CTRL    0x50
#define TAS5805M_REG_AUTO_MUTE_TIME    0x51
#define TAS5805M_REG_ANA_CTRL          0x53
#define TAS5805M_REG_AGAIN             0x54
#define TAS5805M_REG_ADR_PIN_CTRL      0x60
#define TAS5805M_REG_ADR_PIN_CONFIG    0x61
#define TAS5805M_REG_DSP_MISC          0x66
#define TAS5805M_REG_DIE_ID            0x67
#define TAS5805M_REG_POWER_STATE       0x68
#define TAS5805M_REG_AUTOMUTE_STATE    0x69
#define TAS5805M_REG_CHAN_FAULT        0x70
#define TAS5805M_REG_GLOBAL_FAULT1     0x71
#define TAS5805M_REG_GLOBAL_FAULT2     0x72
#define TAS5805M_REG_OT_WARNING        0x73
#define TAS5805M_REG_FAULT_CLEAR       0x78

/* DEVICE_CTRL_2 [1:0] - operating state */
#define TAS5805M_STATE_DEEP_SLEEP      0x00
#define TAS5805M_STATE_SLEEP           0x01
#define TAS5805M_STATE_HIZ             0x02
#define TAS5805M_STATE_PLAY            0x03
/* Bit 3 (0x08) ORed with the above = software mute */
#define TAS5805M_STATE_MUTE_BIT        0x08

/* DEVICE_CTRL_1 bit 2 - BTL (0) vs PBTL (1) output stage wiring */
#define TAS5805M_DEVICE_CTRL_1_PBTL    (1 << 2)

/* FAULT_CLEAR */
#define TAS5805M_ANALOG_FAULT_CLEAR    0x80

/* Digital volume: 0x00 = +24 dB ... 0x30 (48) = 0 dB ... 0xFF = mute.
 * See tas5805m_set_volume() in tas5805m.c. */
#define TAS5805M_VOLUME_0DB            0x30
#define TAS5805M_VOLUME_MUTE           0xFF

/* SAP_CTRL1 (0x33): [5:4] audio format, [1:0] word length.
 * See the header comment above re: confidence level on these bits. */
#define TAS5805M_SAP_FMT_I2S           (0x0 << 4)
#define TAS5805M_SAP_FMT_TDM           (0x1 << 4)
#define TAS5805M_SAP_FMT_RJ            (0x2 << 4)
#define TAS5805M_SAP_FMT_LJ            (0x3 << 4)
#define TAS5805M_SAP_WLEN_16           0x0
#define TAS5805M_SAP_WLEN_20           0x1
#define TAS5805M_SAP_WLEN_24           0x2
#define TAS5805M_SAP_WLEN_32           0x3

#endif /* TAS5805M_REGS_H */

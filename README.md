# Bernard

A desk robot: a cube with LED matrix eyes, a screen, a light top, a radar
to see people come, and a bonus board that plays music from an SD card.

| Folder | What |
|---|---|
| [`pcb_design/`](pcb_design) | the boards (KiCad): main board, bonus board, power, front panel, LED matrix, touch |
| [`mechanical/`](mechanical/README.md) | the body and the speaker enclosure (FreeCAD, 3D printing) |
| [`software/firmware/main_pcb/`](software/firmware/main_pcb) | main board firmware (ATmega2560) |
| [`software/firmware/bonus_pcb/`](software/firmware/bonus_pcb/README.md) | bonus board firmware (ATmega1284P, SD card + amp) |
| [`software/firmware/tool/flasher/`](software/firmware/tool/flasher/README.md) | relay firmware to flash the bonus board through the main |
| [`software/pc_companion/`](software/pc_companion/README.md) | the PC app: flash, SD card, control, logs (`bernard`) |
| [`software/tools/`](software/tools/README.md) | development tools |
| [`software/docs/`](software/docs/API.md) | how the PC and the boards talk to each other |

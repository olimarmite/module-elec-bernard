# Development tools

Tools for working on the robot, outside the user app (the PC companion,
`software/pc_companion`).

| Tool | What |
|---|---|
| [`matrix-eyes-mcp/`](matrix-eyes-mcp/README.md) | editor of the eyes' animations (two 8×8 MAX7219 matrices) in the browser, as an MCP server so Claude Code can draw and export them as C (`.h` / `.c`) |

Tools tied to one firmware live next to it:

- [`firmware/bonus_pcb/tools/`](../firmware/bonus_pcb/tools/README.md): speaker EQ generator, SD card preparation
- [`firmware/tool/flasher/`](../firmware/tool/flasher/README.md): the main board as a relay to flash the bonus board

Mechanical tools (FreeCAD scripts, checks) live with the parts in
[`mechanical/`](../../mechanical/README.md).

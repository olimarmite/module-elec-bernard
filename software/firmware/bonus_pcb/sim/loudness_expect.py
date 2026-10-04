"""Print the loudness shelf gain (dB) the firmware should use at a volume,
read from the generated table (sim check helper)."""
import re
import sys

text = open(sys.argv[1]).read()
volume = int(sys.argv[2], 0)
table = [int(v) for v in re.search(r"PROGMEM = \{\s*([^}]*)\}", text).group(1).split(",")]
index = min(max(volume - 0x30, 0), len(table) - 1)
print(table[index] / 2 if "LOUDNESS_ENABLED 1" in text else 0)

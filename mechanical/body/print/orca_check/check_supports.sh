#!/bin/sh
# Slice every print/*.3mf (not the frozen, already printed ones) in OrcaSlicer (flatpak) with Bambu Lab P1S 0.4 / 0.20 mm Standard /
# Bambu PLA Basic, AUTO SUPPORTS ON, and report how many support features Orca generates.
# No re-arrange: the files are sliced where they sit on the plate, as the user gets them.
# Usage: sh print/orca_check/check_supports.sh
D=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$D"); O=$(mktemp -d)
for f in "$P"/*.3mf; do
  n=$(basename "$f" .3mf); mkdir -p "$O/$n"
  if grep -q "\"$n\"" "$(dirname "$P")/frozen.json"; then printf "%-20s printed (frozen), skipped\n" "$n"; continue; fi
  flatpak run --filesystem=/tmp --filesystem=home com.orcaslicer.OrcaSlicer \
    --load-settings "$D/machine.json;$D/process.json" --load-filaments "$D/filament.json" \
    --slice 0 --arrange 0 --outputdir "$O/$n" "$f" >/dev/null 2>&1
  g="$O/$n/plate_1.gcode"
  if [ -f "$g" ]; then
    printf "%-20s supports=%-3s %s\n" "$n" "$(grep -c -E '^; FEATURE: Support' "$g")" \
      "$(grep -m1 '^; model printing time' "$g" | sed 's/; model printing time: //;s/;.*//')"
  else
    printf "%-20s FAILED (%s)\n" "$n" "$(grep error_string "$O/$n/result.json")"
  fi
done
rm -rf "$O"

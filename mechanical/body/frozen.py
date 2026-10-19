# Frozen (already printed) parts: their files must not change any more.
# The registry is frozen.json: part name -> printed date, note, files with their sha256.
#   python3 frozen.py            -> check the frozen files are unchanged (exit 1 if not)
#   python3 frozen.py freeze <part> "<note>"  -> register a printed part
# To change a printed part, make a NEW version (e.g. part1_base_v2.py) instead.
import hashlib
import json
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "frozen.json")

def sha256(path):
    with open(os.path.join(HERE, path), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def load():
    if not os.path.exists(REGISTRY):
        return {}
    with open(REGISTRY) as f:
        return json.load(f)

def is_frozen(part):
    return part in load()

def frozen_files():
    return {path: digest for entry in load().values() for path, digest in entry["files"].items()}

def check():
    """Return the list of frozen files that changed or disappeared."""
    bad = []
    for path, digest in frozen_files().items():
        if not os.path.exists(os.path.join(HERE, path)) or sha256(path) != digest:
            bad.append(path)
    return bad

def freeze(part, note, files):
    reg = load()
    reg[part] = {"printed": date.today().isoformat(), "note": note,
                 "files": {p: sha256(p) for p in files}}
    with open(REGISTRY, "w") as f:
        json.dump(reg, f, indent=2)
        f.write("\n")

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "freeze":
        part = sys.argv[2]
        note = sys.argv[3] if len(sys.argv) > 3 else ""
        files = [p for p in (f"{part}.py", f"{part}.FCStd", f"{part}.step", f"{part}.stl",
                             f"print/{part}.3mf", f"print/{part}.stl") if os.path.exists(os.path.join(HERE, p))]
        freeze(part, note, files)
        print(f"frozen {part}: {files}")
    else:
        bad = check()
        for p in bad:
            print(f"FROZEN FILE CHANGED: {p} (part already printed, make a new version instead)")
        sys.exit(1 if bad else 0)

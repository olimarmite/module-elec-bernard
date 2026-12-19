#!/usr/bin/env python3
"""Render the exploded view of Bernard (assets/exploded.png) from the SolidCraft assembly.

Bernard.sc holds the printed parts (native, native/*.sc), the boards of the cube and the speaker enclosure.
This script adds the three boards of the base and their top copper, spreads the components apart and takes
the picture. The design with those boards is kept beside Bernard.sc (_exploded.sc) until a source changes.

Run: python3 exploded.py        (SOLIDCRAFT_CLI = another solidcraft-cli; needs about 1.5 GB of free memory)
"""
import json, math, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BOARDS = os.path.join(HERE, "..", "boards")
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "assets", "exploded.png"))
CLI = os.environ.get("SOLIDCRAFT_CLI", "solidcraft-cli")
ENV = {**os.environ, "APPIMAGE_EXTRACT_AND_RUN": "1"}       # the AppImage runs without FUSE

BOARD, PART, JST, COPPER = "#1f7a45", "#2c2c30", "#f1efe6", "#6fd493"   # board, components, JST headers, tracks


def rot(axis, deg, t=(0, 0, 0)):
    """Row-major 3x4 placement: a rotation about x or z, then a translation."""
    c, s = round(math.cos(math.radians(deg)), 12), round(math.sin(math.radians(deg)), 12)
    r = {"z": [c, -s, 0, s, c, 0, 0, 0, 1], "x": [1, 0, 0, 0, c, -s, 0, s, c]}[axis]
    return r[0:3] + [t[0]] + r[3:6] + [t[1]] + r[6:9] + [t[2]]


# The boards of the base: flat on the floor, laid out as on the photos of the open robot (estimated by eye,
# which is why they are not in Bernard.sc): main board along the right wall, power board beside it, bonus
# board on the left. Then their top copper, in the frame of each board (tracks_*.step are not in the
# repository: `freecadcmd ../boards/tracks.py` makes them; without them the boards are drawn bare).
BASE_BOARDS = [
    ("PCB_Main", "pcb_main_full.step", rot("z", 90, (112.8, 55, -38))),       # 88 x 44
    ("PCB_Alim", "pcb_alim_full.step", rot("z", 0, (0, 225, -38))),           # 60 x 60
    ("PCB_Bonus", "pcb_bonus_full.step", rot("z", 90, (-62.5, -37.2, -38))),  # 110 x 55
]
BASE_BOARDS += [(n.replace("PCB_", "Tracks_"), f"tracks_{n[4:].lower()}.step", m) for n, _, m in BASE_BOARDS]
BASE_BOARDS = [b for b in BASE_BOARDS if os.path.exists(os.path.join(BOARDS, b[1]))]     # no tracks_*.step: no copper
HEADER_H = 8.5          # the pin headers of the main board (stand-ins this high) are left out of the view

EXPLODE = {             # component -> how far it moves (mm)
    "BaseBox": (0, 0, -215), "PCB_Main": (0, 0, -150), "PCB_Alim": (0, 0, -150), "PCB_Bonus": (0, 0, -150),
    "Tracks_Main": (0, 0, -150), "Tracks_Alim": (0, 0, -150), "Tracks_Bonus": (0, 0, -150),
    "BaseTop": (0, 0, -50),
    "PCB_BaseFront": (0, -95, -215), "PotKnob": (0, -165, -215),
    "ButtonCap1": (0, -165, -215), "ButtonCap2": (0, -165, -215), "ButtonCap3": (0, -165, -215),
    "BodyFront": (0, -150, 0), "FrontPanel": (0, -300, 0),
    "PCB_Eye_L": (0, -55, 0), "PCB_Eye_R": (0, -55, 0), "PCB_Touch": (0, -55, 0), "PCB_SD": (0, -55, 0),
    "BodyBack": (0, 130, 0), "SideBack": (0, 240, 0), "SpeakerFrame": (0, 60, 0),
    "BodyLeft": (-90, 0, 0), "SideLeft": (-210, 0, 0), "BodyRight": (90, 0, 0), "SideRight": (210, 0, 0),
    "ServoRib": (0, 0, 25), "Crank": (0, 0, 25), "LeafLink": (0, 0, 25), "TopFrame": (0, 0, 70),
    "LightBase": (0, 0, 125), "WireFrame": (0, 0, 170), "WireCover": (0, 0, 195), "Diffuser": (0, 0, 225),
    "Leaf": (0, 0, 265),
}
TRANSLUCENT = {"FrontPanel": 0.3, "Front": 0.4, "BaseTop": 0.4, "Diffuser": 0.45}   # bodies hiding the boards
CAMERA = {"target": [80, 40, 52], "yaw": 0.6, "pitch": 0.35, "distance": 1040}
SIZE = 1100


def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, env=ENV)
    if r.returncode:
        sys.exit(f"solidcraft-cli {args[0]}: {r.stderr.strip()[-800:] or 'stopped (out of memory?)'}")


def run(script, design):
    """Run a command script on the design, save it, return the results of the commands."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(script, f)
    res = design + ".results.json"
    cli("run", f.name, "--in", design, "--save", design, "--results", "--json-out", res, "--quiet")
    os.unlink(f.name)
    results = json.load(open(res))
    os.unlink(res)
    if os.path.exists(design + ".bak"):
        os.unlink(design + ".bak")
    return results


def bodies_of(design):
    res = design + ".eval.json"
    cli("eval", design, "--json-out", res)
    bodies = json.load(open(res))["bodies"]
    os.unlink(res)
    return bodies


def colours(design):
    """The base boards come in without colours: the board green, its JST headers cream, the rest dark,
    the tracks light green."""
    jst = json.load(open(os.path.join(BOARDS, "jst_volumes.json")))        # written by ../boards/pcb_import.py
    bodies, out = bodies_of(design), []
    for name, f, _ in BASE_BOARDS:
        mine = [b for b in bodies if b["name"] == name or b["name"].startswith(name + " (")]
        if name.startswith("Tracks_"):
            out.append((COPPER, [b["name"] for b in mine]))
            continue
        thick = lambda b: 2 * b["volume_mm3"] / b["area_mm2"]              # of a plate, whatever way it is turned
        board = max((b for b in mine if thick(b) < 2.2), key=lambda b: b["area_mm2"])["name"]
        vols = jst.get(f.split("_")[1], [])                                # pcb_main_full.step -> main
        plugs = [b["name"] for b in mine if any(abs(b["volume_mm3"] - v) < 0.005 * v for v in vols)]
        out += [(BOARD, [board]), (JST, plugs), (PART, [b["name"] for b in mine if b["name"] not in plugs + [board]])]
    return [{"command": "appearance.assign", "params": {"bodies": names, "color": c}} for c, names in out if names]


def with_base_boards():
    """Bernard.sc plus the base boards, beside it so that its links to native/ still resolve."""
    design = os.path.join(HERE, "_exploded.sc")
    sources = [os.path.join(HERE, "Bernard.sc")] + [os.path.join(BOARDS, f) for _, f, _ in BASE_BOARDS]
    if os.path.exists(design) and all(os.path.getmtime(p) <= os.path.getmtime(design) for p in sources):
        return design
    shutil.copy(sources[0], design)
    results = run([{"command": "file.insert_step", "params": {"path": os.path.abspath(p), "name": n, "matrix": m}}
                   for p, (n, _, m) in zip(sources[1:], BASE_BOARDS)], design)
    names = [r.get("bodies", []) for r in results if isinstance(r, dict) and "component" in r]
    run([{"command": "body.rename", "params": {"bodies": b, "name": n}} for (n, _, _), b in zip(BASE_BOARDS, names) if b], design)
    run(colours(design), design)
    return design


if __name__ == "__main__":
    design = with_base_boards()
    script = [{"command": "occurrence.move", "params": {"occurrence": name + ":1", "translate": list(t), "move_grounded": True}}
              for name, t in EXPLODE.items()]
    headers = [b["name"] for b in bodies_of(design) if b["name"].startswith("PCB_Main")
               and abs(b["bbox"]["max"][2] - b["bbox"]["min"][2] - HEADER_H) < 0.05]
    script.append({"command": "browser.visibility", "params": {"visible": False, "items": headers}})
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(script, f)
    cli("snapshot", f.name, "--in", design, "--out", OUT, "--width", str(SIZE), "--height", str(SIZE),
        "--camera", json.dumps(CAMERA), "--no-grid", "--no-axes", "--quality", "fine",
        *sum((["--body", f"{n}:opacity={o}"] for n, o in TRANSLUCENT.items()), []))
    os.unlink(f.name)
    print(os.path.relpath(OUT, HERE))

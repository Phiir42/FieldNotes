"""Checks the parts of the sheet painter (tools/sheet_painter.py) that write
into the project: the way in set, moved and taken out of a definition without
harm to the rest of it, and "Tidy" drawing a wall round painted ground.

    python tools/test_painter.py
"""
import glob, os, sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheet_painter as sp

bad = 0


def check(what, ok):
    global bad
    if not ok:
        print("FAILED:", what)
        bad += 1


def run(text):
    g = {}
    exec(text, g)
    return g["MAP"]


def comments(text):
    return [l.strip() for l in text.splitlines() if l.strip().startswith("#")]


sheets = 0
for path in sorted(glob.glob(os.path.join(sp.map_editor.DEFS, "*.py"))):
    with open(path, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    MAP = run(text)
    for n, floor in enumerate(MAP["floors"]):
        if "art" not in floor:
            continue
        sheets += 1
        name = "%s, %s" % (os.path.basename(path), floor["art"])
        put = sp.with_portal(text, floor["art"], (12, 34))
        got = run(put)
        check(name + ": the way in is set", got["floors"][n].get("portal") == (12, 34))
        check(name + ": nothing else changes", all(
            {k: v for k, v in a.items() if k != "portal"} == {k: v for k, v in b.items() if k != "portal"}
            for a, b in zip(got["floors"], MAP["floors"])) and {k: v for k, v in got.items() if k != "floors"}
            == {k: v for k, v in MAP.items() if k != "floors"})
        check(name + ": only this floor has it", all("portal" not in f or i == n or "portal" in MAP["floors"][i]
                                                     for i, f in enumerate(got["floors"])))
        check(name + ": comments stay", comments(put) == comments(text))
        moved = sp.with_portal(put, floor["art"], (56, 78))
        check(name + ": the way in moves", run(moved)["floors"][n]["portal"] == (56, 78) and moved.count('"portal"') == put.count('"portal"'))
        gone = sp.with_portal(put, floor["art"], None)
        check(name + ": the way in comes out", "portal" not in run(gone)["floors"][n])
        if "portal" not in floor:
            check(name + ": and the definition is as it was", gone == text)

# Tidy: a square of floor with a rock in it and a pool gets a wall round it
k = sp.info.__globals__["levels"]
img = np.zeros((sp.H, sp.W, 3), np.uint8) + 110
img[200:400, 300:600] = k.HIGH
img[280:320, 420:460] = k.WALL      # a pillar
img[340:380, 500:560] = k.WATER
out = np.asarray(sp.tidy(Image.fromarray(img)))
floor, rock, water = sp.kinds_of(Image.fromarray(out))
check("tidy keeps the floor", floor[250, 350] and floor[390, 310])
check("tidy keeps the pillar", rock[300, 440])
check("tidy keeps the pool", water[360, 530])
check("tidy draws a wall round the ground", rock[200 - 5, 450] and rock[300, 600 + 5] and rock[400 + sp.BAND - 2, 450])
check("tidy leaves the page beyond it empty", (out[200 - sp.BAND - 6, 450] == 110).all() and (out[50, 50] == 110).all())
again = np.asarray(sp.tidy(Image.fromarray(out)))
check("tidy done twice changes nothing more", (again == out).all())

print("%d painted sheets' definitions and the tidy checked, %d problems" % (sheets, bad))
sys.exit(1 if bad else 0)

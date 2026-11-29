"""Checks the parts of the sheet painter (tools/sheet_painter.py) that write
into the project: the way in set, moved and taken out of a definition without
harm to the rest of it, and "Tidy" drawing a wall round painted ground.

    python tools/test_painter.py
"""
import contextlib, glob, io, os, sys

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
# a layout whose kinds are blended into one another at their edges, as a browser's canvas hands it over
from PIL import ImageFilter
soft = np.asarray(sp.tidy(Image.fromarray(out).filter(ImageFilter.GaussianBlur(1))))
check("tidy takes no blended edge of the wall for floor", (soft[200 - sp.BAND - 6, 450] == 110).all()
      and (np.abs(soft.astype(int) - 110).max(axis=2) > 0).sum() <= (np.abs(out.astype(int) - 110).max(axis=2) > 0).sum() * 1.03)
check("tidy rounds the wall's corners", (out[200 - sp.BAND + 1, 300 - sp.BAND + 1] == 110).all())

# A part painted again (codex_sheet.part), with a painter that hands the underpainting back in
# other colours: it is set into the painting inside the rectangle only, in the painting's colours
import tempfile
c = sp.codex_sheet
with tempfile.TemporaryDirectory() as tmp:
    real = c.ROOT, c.HAND, c.ask
    c.ROOT, c.HAND = tmp, os.path.join(tmp, "tools", "art", "layout")
    for d in (c.HAND, os.path.join(tmp, "tools", "art", "raw"), os.path.join(tmp, "refs", "minimap")):
        os.makedirs(d)
    Image.fromarray(out).save(os.path.join(c.HAND, "t.png"))
    rng = np.random.default_rng(1)
    painted = np.clip(out.astype(np.int16) + rng.integers(-6, 7, out.shape), 0, 255).astype(np.uint8)
    painted[285:300, 425:440] = k.HIGH                      # a spot of floor on the pillar: what a part is repainted for
    raw = os.path.join(tmp, "tools", "art", "raw", "t.png")
    Image.fromarray(painted).save(raw)
    asked = []

    def fake(prompt, pictures):
        asked.append(pictures)
        shown = np.asarray(Image.open(pictures[0]).convert("RGB")).astype(np.int16)
        return Image.fromarray(np.clip(shown + (14, -9, 11), 0, 255).astype(np.uint8))
    c.ask = fake
    try:
        box = (400, 260, 480, 340)
        with contextlib.redirect_stdout(io.StringIO()):
            check("a part is painted", c.part("t", box))
        got = np.asarray(Image.open(raw).convert("RGB")).astype(np.int16)
        inside = np.zeros(got.shape[:2], bool)
        inside[box[1]:box[3], box[0]:box[2]] = True
        check("the painter is shown the part's layout and the painting now", len(asked) == 1 and len(asked[0]) >= 2)
        check("nothing outside the part changes", (got[~inside] == painted[~inside]).all())
        check("the pillar is whole again", np.abs(got[285:300, 425:440] - np.array(k.WALL)).max() < 30)
        check("the part takes the painting's colours", np.abs(got[270, 440] - painted[270, 300].astype(np.int16)).max() < 14)
        check("the painting as it was is kept", (np.asarray(Image.open(os.path.join(tmp, "refs", "minimap", "t-before-part.png"))) == painted).all())
        for wrong in ((400, 260, 410, 340), (-5, 0, 80, 80), (0, 0, sp.W + 1, 80)):
            try:
                c.part("t", wrong)
                check("a part off the sheet or too small is turned away", False)
            except ValueError:
                pass
        # A painter that hands back a picture of something else: it is not set into the painting
        before = np.asarray(Image.open(raw).convert("RGB")).copy()

        def other(prompt, pictures):
            y, x = np.mgrid[0:sp.H, 0:sp.W]
            return Image.fromarray(np.stack([(x * 7 + y * 3) % 256, (x * 2 + y * 5) % 256, (x + y) % 256], -1).astype(np.uint8))
        c.ask = other
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            check("a picture of something else is not taken for a part", c.part("t", box) is False)
        check("and says so", "something else" in said.getvalue())
        check("and leaves the painting as it was", (np.asarray(Image.open(raw).convert("RGB")) == before).all())
        c.ask = fake
        # A painting kept as large as it was painted stays so, whatever the desk does to it,
        # and is changed only where the desk changed it
        mm = sp.make_maps
        large = Image.fromarray(painted).resize(mm.BIG, Image.BICUBIC)
        large = Image.fromarray(np.clip(np.asarray(large).astype(np.int16) + rng.integers(-5, 6, (mm.BIG[1], mm.BIG[0], 3)), 0, 255).astype(np.uint8))
        large.save(raw)
        seen = np.asarray(c.small(large)).copy()
        edit = seen.copy()
        edit[100:120, 700:740] = (200, 30, 30)                  # a touch of the brush, at the sheet's size
        kept = sp.onto(raw, Image.fromarray(edit))
        check("a touched-up large painting stays large", kept.size == mm.BIG)
        ka, la = np.asarray(kept).astype(np.int16), np.asarray(large).astype(np.int16)
        check("the touch is on it", np.abs(ka[165, 1100] - (200, 30, 30)).max() < 25)
        far = np.ones(ka.shape[:2], bool)
        far[130:210, 1040:1170] = False
        check("and the rest is as it was, to the pixel", (ka[far] == la[far]).all())
        check("a large painting saved untouched is the same", (np.asarray(sp.onto(raw, Image.fromarray(seen))) == np.asarray(large)).all())
        with contextlib.redirect_stdout(io.StringIO()):
            check("a part is painted into a large painting", c.part("t", box))
        after = Image.open(raw).convert("RGB")
        check("which stays large", after.size == mm.BIG)
        aa = np.asarray(after).astype(np.int16)
        k2 = mm.BIG[0] / sp.W
        out2 = np.ones(aa.shape[:2], bool)
        out2[int(box[1] * k2):int(box[3] * k2) + 1, int(box[0] * k2):int(box[2] * k2) + 1] = False
        check("with nothing outside the part changed", (aa[out2] == la[out2]).all())
        check("and the pillar whole", np.abs(aa[int(292 * k2), int(432 * k2)] - np.array(k.WALL)).max() < 40)
    finally:
        c.ROOT, c.HAND, c.ask = real

print("%d painted sheets' definitions and the tidy checked, %d problems" % (sheets, bad))
sys.exit(1 if bad else 0)

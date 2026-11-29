"""Lift a painted sheet's dungeon off its own parchment and set it on the
journal's blank parchment, so that only the dungeon differs from the blank
sheet and uncovering an area never shows a patch of off-colour paper.

    python tools/settle_sheet.py <slug> [...]     (rewrites tools/art/<slug>.png)
    python tools/settle_sheet.py --show <slug>    (also refs/preview/<slug>-shown.png:
                                                   how much of the painting shows where)

The painting (from tools/codex_sheet.py) comes on parchment of its own tone.
The paper's tone is estimated across the page; whatever stands out from it is
the dungeon (pale floors count as paper, which is how the game's own sheets
look). The painting's colours are shifted so its paper matches the blank
sheet's, and the dungeon is laid over the blank sheet with a soft edge. The untouched painting
is kept as tools/art/raw/<slug>.png. A painting larger than the sheet
(1536x1024, as Codex makes it) is worked out at the sheet's size and finished
as large, so that it ships finer than the game's own sheets.
"""
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import codex_sheet
import make_maps as m

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "tools", "art")
ROUGH = 45     # colour distance from the page-edge paper that is surely dungeon
NEAR, FAR = 9, 24  # distance from the paper around: below NEAR is paper, above FAR is drawing
FEATHER = 1.5  # px of soft edge
# Sheets whose pale ground is floor, not paper: everything inside the dungeon's
# outline is kept, so open ground (marsh, clearings) does not show as holes.
FILL = {"excavation-site-wetlands"}
# Sheets whose dungeon is told from its layout, not its colour: a cave's sandy floor
# is the colour of the paper. The layout reference the painting was made from
# (refs/minimap/<slug>-layout.png, flat grey around the dungeon) gives the outline,
# widened by the painted walls and by what the painter moved.
OUTLINE = {"wailing-caverns-lower": -4, "wailing-caverns-upper": -4}   # px to widen it; below zero: px its edge fades over  # px to widen it

# The game's sheets mark each boss with a small painted skull and the way in with a swirl.
# A painted sheet gets the same marks, lifted from the game's own sheet of Wailing Caverns
# (where on it, and how big) and set where the definition pins the bosses ("bosses") and
# the way in (a floor's "portal").
WASH = 42   # px the wash reaches
WASHES = [(150, 178, 120), (176, 140, 170), (214, 170, 70), (196, 120, 110), (130, 150, 190), (120, 170, 160)]
MARKS = {"skull": (344, 91, 11), "portal": (463, 395, 13)}


FADE = (8, 30)   # px from the portal: nearer than the first the painting is gone, by the second it is whole


def spots(slug):
    """[(kind, x, y)]: the marks a painted sheet gets. Only a sheet painted from an
    underpainting in the game's flat style has them painted on: on the busier sheets painted
    from a minimap the skull does not read, and the journal's own marks do."""
    out = []
    if not codex_sheet.about(slug)[2]:
        return out
    for dungeon in m.definitions():
        for f, floor in enumerate(dungeon["floors"], 1):
            if floor.get("art") == slug:
                out += [("skull", x, y) for g, x, y in dungeon.get("bosses", {}).values() if g == f]
                out += [("portal", *floor["portal"])] if "portal" in floor else []
    return out


def fade(slug, mask):
    """The dungeon's mask thinned out towards the portal: the game's sheets do not draw the
    way up to an instance, the drawing fades into the paper where its swirl is."""
    for kind, x, y in spots(slug):
        if kind == "portal":
            ys, xs = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
            mask = mask * np.clip((np.hypot(xs - x, ys - y) - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)[..., None]
    return mask


def marks(slug, out):
    """The sheet with its bosses' skulls and its portal's swirl painted on."""
    if not spots(slug):
        return out
    src = np.asarray(Image.open(os.path.join(ROOT, "refs", "wailing-caverns-1.png")).convert("RGB")).astype(np.float32)
    # the game's sheets wash the floor round each boss in a colour of its own
    layout = os.path.join(ROOT, "refs", "minimap", slug + "-layout.png")
    if os.path.exists(layout):
        kinds = codex_sheet.classes(layout)
        floor = np.asarray(Image.fromarray(((kinds[0] | kinds[2]) * 255).astype(np.uint8))
                           .filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255
        ys, xs = np.mgrid[0:out.shape[0], 0:out.shape[1]]
        for i, (kind, x, y) in enumerate(s for s in spots(slug) if s[0] == "skull"):
            a = np.clip(1 - np.hypot(xs - x, ys - y) / WASH, 0, 1) ** 0.7 * floor * 0.42
            out = out * (1 - a[..., None]) + np.array(WASHES[i % len(WASHES)], np.float32) * a[..., None]
    for kind, x, y in spots(slug):
        cx, cy, r = MARKS[kind]
        n = r + 6
        ys, xs = np.mgrid[-n:n + 1, -n:n + 1]
        far = np.hypot(xs, ys)
        patch = src[cy - n:cy + n + 1, cx - n:cx + n + 1]
        # the mark as light and shade on its own ground, laid on the ground here
        ground = np.median(patch[(far > r + 3) & (far <= n)], axis=0)
        ratio = np.clip(patch / ground, 0.35, 1.6)
        a = np.clip((r + 3 - far) / 3, 0, 1)[..., None]
        here = out[y - n:y + n + 1, x - n:x + n + 1]
        here[:] = np.clip(here * (1 - a) + here * ratio * a, 0, 255)
    return out


FONTS = [r"C:\Windows\Fonts\palab.ttf", r"C:\Windows\Fonts\georgiab.ttf"]
INK, GOLD = (38, 24, 8), (240, 208, 122)


def labels(slug, out):
    """The sheet with the names the sheet painter put on it (codex_sheet.extras), written as
    the game's sheets write theirs: small gold capitals with a dark edge."""
    wanted = codex_sheet.extras(slug).get("labels") or []
    if not wanted:
        return out
    from PIL import ImageFont
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)
    face = next((f for f in FONTS if os.path.exists(f)), None)
    for label in wanted:
        font = ImageFont.truetype(face, int(label.get("size", 11))) if face else ImageFont.load_default()
        draw.multiline_text((label["x"], label["y"]), label["text"].upper(), font=font, fill=GOLD, anchor="mm",
                            align="center", spacing=1, stroke_width=1, stroke_fill=INK)
    return np.asarray(img).astype(np.float32)


def fill_holes(on):
    """on: bool array -> on, plus every region it encloses (not reached from the page edge)."""
    im = Image.fromarray(np.pad(on, 1).astype(np.uint8) * 255)
    ImageDraw.floodfill(im, (0, 0), 128)
    return (np.asarray(im)[1:-1, 1:-1] != 128)


def settle(slug, blank):
    path = os.path.join(ART, slug + ".png")
    raw = os.path.join(ART, "raw", slug + ".png")
    os.makedirs(os.path.dirname(raw), exist_ok=True)
    if not os.path.exists(raw):
        shutil.copyfile(path, raw)
    large = Image.open(raw).convert("RGB")      # (a painting larger than the sheet is finished as large)
    P = np.asarray(codex_sheet.small(large)).astype(np.float32)
    B = blank.astype(np.float32)

    def gauss(a, r):
        if a.ndim == 2:
            # PIL blurs 8-bit images only: values here are 0..255 or 0..1
            k = 255.0 if a.max() <= 1.0 else 1.0
            im = Image.fromarray(np.clip(a * k, 0, 255).astype(np.uint8))
            return np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / k
        return np.dstack([gauss(a[..., c], r) for c in range(a.shape[2])])

    def wide(a, r):
        # the same blur worked in fractions, for the paper's tone: in whole 8-bit steps a wide
        # blur of a nearly empty picture comes out in bands, and deep inside a dungeon, far
        # from any paper, the tone worked from it then shows them as stripes of colour
        k = np.exp(-np.arange(-3 * r, 3 * r + 1) ** 2 / (2.0 * r * r))
        k /= k.sum()
        if a.ndim == 3:
            return np.dstack([wide(a[..., c], r) for c in range(a.shape[2])])
        a = np.pad(a.astype(np.float64), 3 * r, mode="edge")
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 0, a)
        return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 1, a).astype(np.float32)

    def dist(a, b):
        return np.sqrt(((a - b) ** 2).sum(axis=2))

    # A first rough idea of where the dungeon is: far from the colour of a
    # ring just inside the page edge, with room to spare around it.
    ring = np.zeros((m.H, m.W), bool)
    e = int(m.H * 0.07)
    ring[:e], ring[-e:], ring[:, :e], ring[:, -e:] = True, True, True, True
    paper = np.median(P[ring], axis=0)
    soft = gauss(P, 3)
    rough = (dist(soft, paper) > ROUGH).astype(np.float32)
    rough = np.asarray(Image.fromarray((rough * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(31))) / 255.0
    # The paper's own tone drifts across the page: estimate it everywhere from
    # the paper around (a blur that ignores the dungeon).
    free = (1 - rough)[..., None]
    # (deep inside the dungeon there is no paper near: lean on the page-edge colour)
    weight = gauss(free[..., 0], 60)[..., None]
    local = (gauss(P * free, 60) + 0.08 * paper) / (weight + 0.08)
    # (the dungeon is told with the tone as it always was worked, bands and all, so that no
    # sheet's outline moves; the painting's colours are carried with the tone worked finely)
    fine = (wide(P * free, 60) + 0.08 * paper) / (wide(free[..., 0], 60)[..., None] + 0.08)
    # the dungeon: whatever stands out from the paper around it
    d = dist(soft, local)
    mask = np.clip((d - NEAR) / (FAR - NEAR), 0, 1)
    mask = gauss(np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) / 255.0,
                 FEATHER)[..., None]
    mask = np.clip(mask * 1.5, 0, 1)
    known = None
    outline = OUTLINE.get(slug, -4 if codex_sheet.by_hand(slug) else None)
    if outline is not None:
        lay = np.asarray(Image.open(os.path.join(ROOT, "refs", "minimap", slug + "-layout.png")).convert("RGB")
                         .resize((m.W, m.H), Image.LANCZOS)).astype(np.int16)
        on = Image.fromarray(((np.abs(lay - 110).max(axis=2) > 12) * 255).astype(np.uint8))
        # (where water meets a dark line the layout's blended pixels come out the grey of
        # "nothing": such specks are closed, or the sheet fades to paper round them)
        on = on.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
        if outline > 0:
            on = on.filter(ImageFilter.MaxFilter(2 * outline + 1))
            known = on.filter(ImageFilter.GaussianBlur(2))
            mask = (np.asarray(on.filter(ImageFilter.GaussianBlur(3))).astype(np.float32) / 255)[..., None]
        else:   # the layout has the wall itself: its outer edge fades into the paper, as on the game's sheets
            known = on.filter(ImageFilter.GaussianBlur(2))
            inner = on.filter(ImageFilter.MinFilter(2 * -outline + 1))
            mask = (np.asarray(inner.filter(ImageFilter.GaussianBlur(-outline))).astype(np.float32) / 255)[..., None]
        d = np.where(np.asarray(on) > 127, FAR + 1, 0).astype(np.float32)
    if slug in FILL:
        held = fill_holes(mask[..., 0] > 0.5).astype(np.float32)
        mask = np.maximum(mask, gauss(held, FEATHER)[..., None])
    dungeon = (mask[..., 0] > 0.5) * 255
    # carry the painting from its paper's tone to the blank sheet's
    shift = wide(B, 60) - fine
    shifted = np.clip(P + shift, 0, 255)
    mask = fade(slug, mask)
    plain = B * (1 - mask) + shifted * mask
    if "--show" in sys.argv:     # how much of the painting shows at each spot, to look for parts faded by mistake
        os.makedirs(os.path.join(ROOT, "refs", "preview"), exist_ok=True)
        Image.fromarray((mask[..., 0] * 255).astype(np.uint8)).save(os.path.join(ROOT, "refs", "preview", slug + "-shown.png"))
    out = labels(slug, marks(slug, plain.copy()))
    if large.size == (m.W, m.H):
        Image.fromarray(out.astype(np.uint8)).save(path)
    else:
        up = lambda a: m.enlarge(a, large.size)
        wide = np.clip(up(mask[..., 0]), 0, 1)[..., None]
        big = up(B) * (1 - wide) + np.clip(np.asarray(large).astype(np.float32) + up(shift), 0, 255) * wide
        big += up(out - plain)                   # (its marks and names)
        Image.fromarray(np.clip(big, 0, 255).astype(np.uint8)).save(path)
    # where the dungeon is, for make_maps: the solid parts, closed up so that
    # pale floors between walls belong to it, without the faint drift around
    solid = Image.fromarray(((d > FAR) * 255).astype(np.uint8))
    solid = solid.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(2))
    if slug in FILL:
        solid = Image.fromarray(fill_holes(np.asarray(solid) > 127).astype(np.uint8) * 255)
    (known or solid).save(os.path.join(ART, slug + "-mask.png"))
    print("%s: dungeon covers %.0f%% of the sheet" % (slug, 100 * (dungeon > 0).mean()))


if __name__ == "__main__":
    blank, _ = m.blank_parchment()
    for slug in sys.argv[1:]:
        if slug != "--show":
            settle(slug, blank)

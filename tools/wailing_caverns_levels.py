"""Draws the two layout references Wailing Caverns' sheets are painted from:
refs/minimap/wailing-caverns-lower.png and -upper.png, both on the canvas of
refs/minimap/wailing-caverns.png (tools/fetch_wmo_minimap.py) and at its
scale; tools/codex_sheet.py crops each to the middle of its page.

    python tools/wailing_caverns_levels.py

They are drawn from the ground itself, not from the minimap. The minimap is a
render from above: rock of the ceiling shows in it where it hangs over the
floor, and a ledge hides what is under it. Here every triangle of a chamber
that faces up is ground, and of the ground at one spot the lowest is taken
(the highest is some rock's top). Ground too steep to stand on is left out,
so walls, cliffs and pillars are holes in the picture. Water is the chamber's
own (MLIQ) wherever its surface is over the ground.

The cave's chambers do not lie over one another, but one of them is a climb:
the Crag of the Everliving (chamber 3) has its floor at about -106 and, over
it, ledges at -82 to -48 and the plateau at -30 where Serpentis and Verdan
stand. So:
  lower   the way in, the Screaming Gully, the Pit of Fangs, Dreamer's Rock
          and the Crag's floor (below SPLIT);
  upper   the Winding Chasm, which is at the ledges' height, and the whole
          Crag as seen from above, its highest ground on top (up to ROOF:
          above that is the outside of the cave). The Chasm's way out comes
          down onto the Crag's floor and the ledges climb from there, so the
          floor is on this sheet too; the lower sheet shows what of it the
          ledges and the plateau hide.

Needs numpy and Pillow; fetches through fetch_wmo_minimap (which keeps what
it fetched under refs/wmo/).
"""
import os

import numpy as np
from PIL import Image, ImageFilter

import fetch_wmo_minimap as w

BUILD, MAP_ID, NAME = "1.60.1.70862", "43", "wailing-caverns"
CRAG = 3
SPLIT, ROOF = -92.0, -22.0
CAP = -35.0                                              # no chamber's ground is above this, save the Crag's
UPPER = {9, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22}   # the Winding Chasm (WMOAreaTable)
FLAT = 0.6                                               # how far a triangle must face up to be ground
STEEP = 0.15                                             # and to be rock standing on it (less is sheer wall)
WIDE = 17                                                # px: ground not joined to any this wide is a rock's top
ROCK = (84, 60, 44)
NONE = 999.0


def ground(model, g, lo, hi, lowest=True):
    """(height, light, rock) of the ground between two heights at each point of the canvas;
    height is NONE where there is none. rock: something too steep to stand on rises there
    (a wall's foot, a pillar, a boulder's side)."""
    v, tris, _, _ = model.geometry(g)
    px, py = model.to_canvas(v[:, 0], v[:, 1])
    n = np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]])
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
    shade = np.clip(0.55 + 0.45 * (n @ np.array([-0.5, 0.5, 0.7])), 0, 1)
    sign = 1.0 if lowest else -1.0
    out = np.full((model.height, model.width), NONE, np.float32)
    light = np.zeros((model.height, model.width), np.float32)
    rock = np.zeros((model.height, model.width), bool)
    for t in np.where(n[:, 2] > STEEP)[0]:
        i = tris[t]
        x, y, z = px[i], py[i], v[i, 2]
        if z.max() < lo or z.min() >= hi:
            continue
        x0, x1 = int(max(0, np.floor(x.min()))), int(min(model.width - 1, np.ceil(x.max())))
        y0, y1 = int(max(0, np.floor(y.min()))), int(min(model.height - 1, np.ceil(y.max())))
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-9:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l0 = ((y[1] - y[2]) * (xs - x[2]) + (x[2] - x[1]) * (ys - y[2])) / d
        l1 = ((y[2] - y[0]) * (xs - x[2]) + (x[0] - x[2]) * (ys - y[2])) / d
        l2 = 1 - l0 - l1
        zi = l0 * z[0] + l1 * z[1] + l2 * z[2]
        sub, sl = out[y0:y1 + 1, x0:x1 + 1], light[y0:y1 + 1, x0:x1 + 1]
        m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02) & (zi >= lo) & (zi < hi)
        if n[t, 2] <= FLAT:
            rock[y0:y1 + 1, x0:x1 + 1] |= m
            continue
        m &= (sub == NONE) | (sign * zi < sign * sub)
        sub[m] = zi[m]
        sl[m] = shade[t]
    return out, light, rock


def water(model, g):
    """The height of the chamber's water at each point of the canvas, NONE where it has none."""
    liquid = model.geometry(g)[3]
    out = np.full((model.height, model.width), NONE, np.float32)
    if liquid is None:
        return out
    heights, wet, cx, cy, size = liquid
    level = float(np.median(heights[heights != 0])) if (heights != 0).any() else NONE
    for r, c in zip(*np.where(wet)):
        x0, y1 = model.to_canvas(cx + c * size, cy + r * size)
        x1, y0 = model.to_canvas(cx + (c + 1) * size, cy + (r + 1) * size)
        out[max(0, int(round(y0))):max(0, int(round(y1))), max(0, int(round(x0))):max(0, int(round(x1)))] = level
    return out


def paint(parts):
    """A picture of grounds [(height, light, rock, water)]: sand by height, lit by slope, water
    blue, rock dark."""
    h, wd = parts[0][0].shape
    z = np.full((h, wd), NONE, np.float32)
    light = np.zeros((h, wd), np.float32)
    wet = np.zeros((h, wd), bool)
    stone = np.zeros((h, wd), bool)
    for height, lit, rock, liquid in parts:
        stone |= rock
        m = (height != NONE) & (z == NONE)
        z[m], light[m] = height[m], lit[m]
        wet |= m & (liquid != NONE) & (liquid > height + 0.1)    # the pools are a hand deep
    there = z != NONE
    # the flat tops of boulders and pillars: ground joined to no ground of any width
    sand = Image.fromarray((there * 255).astype(np.uint8))
    joined = sand.filter(ImageFilter.MinFilter(WIDE))
    while True:
        more = Image.fromarray(np.minimum(np.asarray(joined.filter(ImageFilter.MaxFilter(3))), np.asarray(sand)))
        if more.tobytes() == joined.tobytes():
            break
        joined = more
    tops = there & (np.asarray(joined) == 0)
    stone = (stone & ~there) | tops
    lo, hi = np.percentile(z[there], [2, 98])
    k = np.clip((z - lo) / max(1.0, hi - lo), 0, 1)[..., None]
    sand = np.array([150, 116, 78]) * (1 - k) + np.array([224, 192, 136]) * k   # low ground darker
    sand = sand * (0.7 + 0.45 * light[..., None])
    sand[wet] = np.array([70, 138, 150]) * (0.85 + 0.2 * light[wet][:, None])
    img = np.zeros((h, wd, 4), np.uint8)
    img[..., :3] = np.clip(sand, 0, 255)
    img[stone, :3] = ROCK
    img[..., 3] = (there | stone) * 255
    # pinholes between triangles closed, specks dropped
    a = Image.fromarray(img[..., 3]).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    # slivers of ground on the walls (thinner than three yards) dropped
    a = a.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))
    out = Image.fromarray(img)
    rgb = out.convert("RGB").filter(ImageFilter.MedianFilter(3))
    out = Image.merge("RGBA", (*rgb.split(), a))
    return out, z


def levels(model):
    lower, upper = [], []
    for g in range(len(model.bounds)):
        liquid = water(model, g)
        if g == CRAG:
            lower.append((*ground(model, g, -NONE, SPLIT), liquid))
            upper.append((*ground(model, g, -NONE, ROOF, lowest=False), liquid))
        else:
            (upper if g in UPPER else lower).append((*ground(model, g, -NONE, CAP), liquid))
    return paint(lower), paint(upper)


def main():
    model = w.Model(BUILD, MAP_ID)
    for name, (img, _) in zip(("lower", "upper"), levels(model)):
        path = os.path.join(w.OUT, "%s-%s.png" % (NAME, name))
        model.finish(img).save(path)
        print(path)


if __name__ == "__main__":
    main()

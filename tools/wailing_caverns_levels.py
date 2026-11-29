"""Draws the two layout references Wailing Caverns' sheets are painted from:
refs/minimap/wailing-caverns-lower.png and -upper.png, both on the canvas of
refs/minimap/wailing-caverns.png (tools/fetch_wmo_minimap.py) and at its
scale; tools/codex_sheet.py crops each to the middle of its page.

    python tools/wailing_caverns_levels.py            (--check: only the report)

They are drawn from the ground itself, not from the minimap. The minimap is a
render from above: rock of the ceiling shows in it where it hangs over the
floor, and a ledge hides what is under it.

How the ground is found (class Ground):
  - every triangle of a chamber that faces up enough to stand on is ground;
    at one spot there can be several, one over another (a bridge over a
    passage, a ledge over the floor), kept as layers;
  - ground is joined to the ground beside it where the step between them is
    one a walker can take. What is joined is one piece. The cave you walk is
    the big pieces (and the beds of its pools, whose banks are too steep to
    join them to the rest); a small piece is the top of a boulder or pillar;
  - of the big pieces at one spot a sheet shows the highest: a bridge is
    drawn over what it crosses, as on any map;
  - where the ground shown falls away to other ground shown (a ledge's edge,
    the side of a bridge) a cliff is drawn;
  - what stands in the cave is told apart by its height: a pillar reaches
    the ceiling and is left open like the cave's wall, a hole in the map;
    a rock is drawn as rock if it is big enough to make you walk round it,
    and left out if not;
  - water is the chamber's own (MLIQ) wherever its surface is over the ground.

The cave's chambers do not lie over one another, but one of them is a climb:
the Crag of the Everliving (chamber 3) has its floor at about -106 and, over
it, ledges at -82 to -48 and the plateau at -30 where Serpentis and Verdan
stand. So:
The great round cavern (chambers 10 and 11) is the cave outside the
instance, before its portal: the model has it, the sheets do not, as the
game's own sheets stop at the portal.
  lower   the way in, the Screaming Gully, the Pit of Fangs, Dreamer's Rock
          and the Crag's floor (below SPLIT);
  upper   the Winding Chasm, which is at the ledges' height, and the whole
          Crag as seen from above (up to ROOF: above that is the outside of
          the cave). The Chasm's way out comes down onto the Crag's floor
          and the ledges climb from there, so the floor is on this sheet
          too; the lower sheet shows what of it the ledges and the plateau
          hide.

The report says how the classic database's spawn points (refs/classicdb) lie
on the ground found, by height too, and how much ground passes over other
ground.

Needs numpy and Pillow; fetches through fetch_wmo_minimap (which keeps what
it fetched under refs/wmo/).
"""
import json, os, sys

import numpy as np
from PIL import Image, ImageFilter

import fetch_wmo_minimap as w

BUILD, MAP_ID, NAME = "1.60.1.70862", "43", "wailing-caverns"
INSTANCE = 43
CRAG = 3
SPLIT, ROOF = -92.0, -22.0
CAP = -35.0                                              # no chamber's ground is above this, save the Crag's
UPPER = {9, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22}   # the Winding Chasm (WMOAreaTable)
BEFORE = {10, 11}                                        # the cave outside, before the portal: on no sheet
FLAT = 0.6                                               # how far a triangle must face up to be ground
STEEP = 0.15                                             # and to be rock standing on it (less is sheer wall)
LAYERS = 4                                               # grounds kept one over another at a spot
APART = 2.5                                              # yards between two of them
STEP = 0.9                                               # yards a walker climbs per pixel (half a yard) at most
BIG = 8000                                               # px: a piece this large is cave; a smaller one is a rock's
                                                         # top or a shelf on a wall nobody walks
SHELF = 1500                                             # px: a small piece this large is a shelf on a wall
PILLAR = 10.0                                            # yards tall: a pillar, whatever the ceiling
MIN_ROCK = 36                                            # px: a rock smaller than three yards across is not drawn
DROP = 2.5                                               # yards between neighbours shown that make a cliff
BAND = 22                                                # px of wall drawn round the ground
LOW, HIGH = (166, 138, 88), (204, 180, 124)              # floor, from the lowest to the highest
WATER, WALL, LINE = (146, 160, 152), (104, 78, 40), (62, 44, 20)
NONE = 999.0


def label(mask):
    """Numbers the joined parts of a mask (by their sides): (labels, -1 outside the mask; count)."""
    ids = np.full(mask.shape, -1, np.int64)
    ids[mask] = np.arange(mask.sum())
    a = np.concatenate([ids[:-1][mask[:-1] & mask[1:]], ids[:, :-1][mask[:, :-1] & mask[:, 1:]]])
    b = np.concatenate([ids[1:][mask[:-1] & mask[1:]], ids[:, 1:][mask[:, :-1] & mask[:, 1:]]])
    parent = np.arange(mask.sum())
    while True:
        pa, pb = parent[a], parent[b]
        if (pa == pb).all():
            break
        np.minimum.at(parent, np.maximum(pa, pb), np.minimum(pa, pb))
        while True:
            up = parent[parent]
            if (up == parent).all():
                break
            parent = up
    roots, inv = np.unique(parent, return_inverse=True)
    out = np.full(mask.shape, -1, np.int64)
    out[mask] = inv
    return out, len(roots)


class Ground:
    def __init__(self, model):
        self.model = model
        h, wd = model.height, model.width
        self.z = np.full((LAYERS, h, wd), NONE, np.float32)
        self.light = np.zeros((LAYERS, h, wd), np.float32)
        self.chamber = np.full((LAYERS, h, wd), -1, np.int16)
        self.rock = np.zeros((len(model.bounds), h, wd), bool)
        self.tall = np.full((h, wd), -NONE, np.float32)    # the highest thing that is not ceiling
        self.roof = np.full((h, wd), NONE, np.float32)     # the lowest ceiling
        self.water = np.full((len(model.bounds), h, wd), NONE, np.float32)
        for g in range(len(model.bounds)):
            self._chamber(g)
        self._join()

    def _chamber(self, g):
        model = self.model
        v, tris, _, liquid = model.geometry(g)
        hi = ROOF if g == CRAG else CAP
        px, py = model.to_canvas(v[:, 0], v[:, 1])
        n = np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]])
        n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
        shade = np.clip(0.55 + 0.45 * (n @ np.array([-0.5, 0.5, 0.7])), 0, 1)
        for t in range(len(tris)):
            i = tris[t]
            x, y, z = px[i], py[i], v[i, 2]
            if z.min() >= hi:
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
            m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02) & (zi < hi)
            box = (slice(y0, y1 + 1), slice(x0, x1 + 1))
            if n[t, 2] < -0.3:
                self.roof[box][m] = np.minimum(self.roof[box][m], zi[m])
                continue
            self.tall[box][m] = np.maximum(self.tall[box][m], zi[m])
            if n[t, 2] <= STEEP:
                continue
            if n[t, 2] <= FLAT:
                self.rock[g][box] |= m
                continue
            for k in range(LAYERS):     # the layer it is part of...
                lay = self.z[k][box]
                hit = m & (lay != NONE) & (np.abs(lay - zi) < APART)
                m = m & ~hit
            for k in range(LAYERS):     # ...or a new one
                lay = self.z[k][box]
                free = m & (lay == NONE)
                lay[free] = zi[free]
                self.light[k][box][free] = shade[t]
                self.chamber[k][box][free] = g
                m = m & ~free
        if liquid is not None:
            heights, wet, cx, cy, size = liquid
            level = float(np.median(heights[heights != 0])) if (heights != 0).any() else NONE
            for r, c in zip(*np.where(wet)):
                ax, by = model.to_canvas(cx + c * size, cy + r * size)
                bx, ay = model.to_canvas(cx + (c + 1) * size, cy + (r + 1) * size)
                self.water[g][max(0, int(round(ay))):max(0, int(round(by))),
                              max(0, int(round(ax))):max(0, int(round(bx)))] = level

    def _join(self):
        """self.piece: which piece of joined ground each layer's point is part of (-1: none);
        self.size: each piece's size in px."""
        there = self.z != NONE
        ids = np.full(self.z.shape, -1, np.int64)
        ids[there] = np.arange(there.sum())
        a, b = [], []
        h, wd = self.z.shape[1:]
        for dy, dx in ((0, 1), (1, 0), (0, 2), (2, 0), (1, 1), (1, -1)):
            reach = STEP * max(1.0, float(np.hypot(dy, dx)))
            p = (slice(0, h - dy), slice(max(0, -dx), wd - max(0, dx)))
            q = (slice(dy, None), slice(max(0, dx), wd - max(0, -dx)))
            for k in range(LAYERS):
                for j in range(LAYERS):
                    ok = there[k][p] & there[j][q] & (np.abs(self.z[k][p] - self.z[j][q]) < reach)
                    a.append(ids[k][p][ok])
                    b.append(ids[j][q][ok])
        a, b = np.concatenate(a), np.concatenate(b)
        parent = np.arange(there.sum())
        while True:
            pa, pb = parent[a], parent[b]
            if (pa == pb).all():
                break
            np.minimum.at(parent, np.maximum(pa, pb), np.minimum(pa, pb))
            while True:
                up = parent[parent]
                if (up == parent).all():
                    break
                parent = up
        _, label, counts = np.unique(parent, return_inverse=True, return_counts=True)
        self.piece = np.full(self.z.shape, -1, np.int64)
        self.piece[there] = label
        self.size = counts
        self.big = there & (counts[np.maximum(self.piece, 0)] >= BIG)
        # the bed of a pool is ground too, though its banks are too steep to join it to the rest
        level = np.stack([np.take_along_axis(self.water, np.maximum(self.chamber[k], 0)[None].astype(np.int64), 0)[0]
                          for k in range(LAYERS)])
        self.big |= there & (level != NONE) & (level > self.z + 0.1)

    def sheet(self, chambers, crag_below=None):
        """What one sheet shows, per point: (height, light, chamber, rock, cliff); height NONE
        where no ground. Of the big pieces at a point, the highest (in the Crag only those below
        crag_below)."""
        mine = np.isin(self.chamber, list(chambers))
        if crag_below is not None:
            mine &= ~((self.chamber == CRAG) & (self.z >= crag_below))
        pick = np.where(self.big & mine, self.z, -NONE)
        k = pick.argmax(axis=0)[None]
        height = np.take_along_axis(pick, k, 0)[0].copy()
        height[height == -NONE] = NONE
        light = np.take_along_axis(self.light, k, 0)[0]
        chamber = np.take_along_axis(self.chamber, k, 0)[0]
        there = height != NONE
        # rock: what is too steep to stand on, and the small pieces (boulders' tops)
        rock = np.zeros(there.shape, bool)
        for g in chambers:
            rock |= self.rock[g]
        rock |= ((self.z != NONE) & ~self.big & mine).any(axis=0)
        rock &= ~there
        # (only beside the ground shown: the Crag's higher walls are not the lower sheet's)
        rock &= np.asarray(Image.fromarray((there * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(41))) > 0
        # cliffs: where the ground shown drops to other ground shown
        edge = np.zeros(there.shape, bool)
        for a, b in (((slice(0, -1), slice(None)), (slice(1, None), slice(None))),
                     ((slice(None), slice(0, -1)), (slice(None), slice(1, None)))):
            d = there[a] & there[b] & (np.abs(height[a] - height[b]) > DROP)
            edge[a] |= d
            edge[b] |= d
        edge = np.asarray(Image.fromarray((edge * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
        # What stands in the way inside the cave: the holes in its ground, and the small pieces
        # (tops) standing over it. Each is a pillar (it meets the ceiling, or is PILLAR yards
        # tall): left open, like the cave's own wall; or a rock big enough to walk round; or
        # nothing a map need show, and then it is floor.
        # (a boulder's top: not a shelf along a wall, which is a piece of some size, nor under water)
        boulder = (self.z != NONE) & ~self.big & mine & (self.size[np.maximum(self.piece, 0)] < SHELF)
        small = np.where(boulder, self.z, -NONE).max(axis=0)
        for g in chambers:
            small[(chamber == g) & (self.water[g] != NONE) & (self.water[g] > small)] = -NONE
        outside, _ = label(~there)
        rim = np.unique(np.concatenate([outside[0], outside[-1], outside[:, 0], outside[:, -1]]))
        inside = ~there & ~np.isin(outside, rim)
        tops = there & (small > height + 1.0)
        parts, n = label(inside | tops)
        ys, xs = np.where(parts >= 0)
        order = np.argsort(parts[ys, xs], kind="stable")
        ys, xs = ys[order], xs[order]
        cuts = np.searchsorted(parts[ys, xs], np.arange(n + 1))
        pillar, stone = np.zeros(there.shape, bool), np.zeros(there.shape, bool)
        for c in range(n):
            yy, xx = ys[cuts[c]:cuts[c + 1]], xs[cuts[c]:cuts[c + 1]]
            box = (slice(max(0, yy.min() - 6), yy.max() + 7), slice(max(0, xx.min() - 6), xx.max() + 7))
            around = there[box] & (parts[box] != c)
            if not around.any():
                continue
            floor = float(np.median(height[box][around]))
            top = float(self.tall[yy, xx].max()) - floor
            roof = self.roof[box][around]
            roof = roof[(roof != NONE) & (roof > floor + 1)]
            roof = float(np.median(roof)) - floor if len(roof) else NONE
            if not inside[yy, xx].any():
                # the ground goes on under it: a boulder lying on the floor if it is low; if high,
                # rock hanging from the ceiling, which is nothing to a walker
                top = float(small[yy, xx].max()) - floor
                if 1.0 < top < 6.0 and len(yy) >= MIN_ROCK:
                    stone[yy, xx] = True
            elif top >= PILLAR or top >= roof - 3:
                if len(yy) >= MIN_ROCK:
                    pillar[yy, xx] = True
                else:
                    stone[yy, xx] = True
            elif top >= 1.5 and len(yy) >= MIN_ROCK:
                stone[yy, xx] = True
            else:   # floor
                gone = ~there[yy, xx]
                height[yy[gone], xx[gone]] = floor
                light[yy[gone], xx[gone]] = 0.8
        there = height != NONE
        rock &= ~there
        return height, light, chamber, (rock | stone) & ~pillar, edge & there & ~stone & ~pillar, pillar

    def paint(self, chambers, crag_below=None):
        """The sheet as an underpainting in the manner of the game's own cave sheets: flat pale
        floor (lower ground a shade darker), flat grey-blue water, and one dark brown for all
        rock - a band of wall round the ground, and the pillars and rocks standing in it as
        blobs of that same wall - with a thin darker line where floor meets rock or drops."""
        height, light, chamber, rock, edge, pillar = self.sheet(chambers, crag_below)
        ground = (height != NONE) & ~rock & ~pillar
        wet = np.zeros(ground.shape, bool)
        for g in chambers:
            wet |= ground & (chamber == g) & (self.water[g] != NONE) & (self.water[g] > height + 0.1)

        def im(a):
            return Image.fromarray((a * 255).astype(np.uint8))

        # pinholes between triangles closed; slivers on the walls (thinner than three yards) dropped
        ground = np.asarray(im(ground).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
                            .filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))) > 0
        ground &= ~pillar & ~rock
        band = np.asarray(im(ground).filter(ImageFilter.MaxFilter(2 * BAND + 1))) > 0
        outside, _ = label(~band)
        rim = np.unique(np.concatenate([outside[0], outside[-1], outside[:, 0], outside[:, -1]]))
        wall = (band | ~np.isin(outside, rim)) & ~ground      # the band, and all rock the cave encloses
        lo, hi = np.percentile(height[ground & (height != NONE)], [2, 98])
        k = np.clip((np.where(height == NONE, lo, height) - lo) / max(1.0, hi - lo), 0, 1)
        k = np.asarray(Image.fromarray((k * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))) / 255.0
        img = np.zeros(ground.shape + (4,), np.uint8)
        img[..., :3] = (np.array(LOW) * (1 - k[..., None]) + np.array(HIGH) * k[..., None])
        img[wet, :3] = WATER
        img[wall, :3] = WALL
        line = wall & (np.asarray(im(ground).filter(ImageFilter.MaxFilter(5))) > 0)
        img[line | (edge & ground), :3] = LINE
        img[..., 3] = (ground | wall) * 255
        return Image.fromarray(img)

    def heights(self, chambers, crag_below=None):
        """The sheet's ground coloured by height (blue low, red high), for tracing over."""
        import colorsys
        height = self.sheet(chambers, crag_below)[0]
        there = height != NONE
        lo, hi = np.percentile(height[there], [1, 99])
        k = (np.clip((np.where(there, height, lo) - lo) / max(1.0, hi - lo), 0, 1) * 255).astype(np.uint8)
        lut = np.array([[int(c * 255) for c in colorsys.hsv_to_rgb(0.66 * (1 - i / 255), 0.8, 0.95)] for i in range(256)], np.uint8)
        img = np.zeros(there.shape + (4,), np.uint8)
        img[..., :3] = lut[k]
        img[..., 3] = there * 255
        return Image.fromarray(img)

    def report(self):
        model = self.model
        pieces = np.unique(self.piece[self.big])
        print("ground: %d big pieces (%s px), %d small ones (rocks' tops)"
              % (len(pieces), ", ".join(str(self.size[p]) for p in pieces), (self.size < BIG).sum()))
        print("one piece of ground over another: %d px" % (self.big.sum(axis=0) > 1).sum())
        lower = self.sheet(set(range(len(model.bounds))) - UPPER - BEFORE, SPLIT)[0]
        upper = self.sheet(UPPER | {CRAG})[0]
        path = os.path.join(w.ROOT, "refs", "classicdb", "creatures.json")
        if not os.path.exists(path):
            return
        on = {"lower": 0, "upper": 0, "both": 0, "hidden under other ground": 0, "on a rock's top": 0, "off the ground": 0}
        odd = []
        for c in json.load(open(path, encoding="utf-8")).values():
            for sp in c.get("spawns", []):
                if sp[0] != INSTANCE:
                    continue
                x, y = (int(v) for v in model.to_canvas(-sp[1], -sp[2]))
                box = (slice(max(0, y - 6), y + 7), slice(max(0, x - 6), x + 7))

                def near(a):
                    return bool(((a[box] != NONE) & (np.abs(a[box] - sp[3]) < 5)).any())
                lo, up = near(lower), near(upper)
                what = ("both" if lo and up else "lower" if lo else "upper" if up else
                        "hidden under other ground" if any(near(np.where(self.big[k], self.z[k], NONE)) for k in range(LAYERS)) else
                        "on a rock's top" if any(near(self.z[k]) for k in range(LAYERS)) else "off the ground")
                on[what] += 1
                if what not in ("lower", "upper", "both"):
                    odd.append("  %s at (%d, %d, %d): %s" % (c["name"], sp[1], sp[2], sp[3], what))
        print("spawn points:", ", ".join("%d %s" % (v, k) for k, v in on.items()))
        print("\n".join(odd))


def main():
    model = w.Model(BUILD, MAP_ID)
    ground = Ground(model)
    ground.report()
    if "--check" in sys.argv:
        return
    for name, chambers, below in (("lower", set(range(len(model.bounds))) - UPPER - BEFORE, SPLIT),
                                  ("upper", UPPER | {CRAG}, None)):
        path = os.path.join(w.OUT, "%s-%s.png" % (NAME, name))
        model.finish(ground.paint(chambers, below)).save(path)
        # (for the sheet painter, tools/sheet_painter.py, to trace over)
        model.finish(ground.heights(chambers, below)).save(path[:-4] + "-heights.png")
        print(path)


if __name__ == "__main__":
    main()

"""Reads an instance that is one big model (a cave, a keep) and stitches its
minimap into one top-down image under refs/minimap/. Such instances have no
minimap tiles of the usual kind (tools/fetch_minimap.py finds none): the
client keeps a few textures per chamber of the model instead.

    python tools/fetch_wmo_minimap.py <game build> <instance map ID> <name>
    python tools/fetch_wmo_minimap.py 1.60.1.70862 43 wailing-caverns
    python tools/fetch_wmo_minimap.py <game build> --model <root file ID> <degrees> <name>
    python tools/fetch_wmo_minimap.py 1.60.1.70862 --model 7748971 15 the-drowned-city-hall

The second form is for a building that is one model among others on an outdoor
map (the Drowned City's flooded hall, Ataal'Byzal: the map's own minimap shows
only the ground above it). The model's root file ID and its turn are read from
the map's placements (MODF in the tiles' obj0 files: the turn to north up is
its yaw plus 270 degrees, less whole quarter turns); the picture is turned
that many degrees anticlockwise and set in the middle of a 3:2 page.

How it is put together (class Model):
  - the map's world file (Map table, WdtFileDataID) names the one model placed
    in it (MODF; its file ID where flag 0x8 is set);
  - the model's root file lists its chambers with their bounds (MOGI), their
    files (GFID), and carries its own number (MOHD);
  - the WMOMinimapTexture table lists, for that number, each chamber's
    textures: squares of 128 yards at 2 px a yard, counted from the chamber's
    lowest corner, each drawn with its second axis running the other way.
The canvas has the model's first axis to the right and its second upwards;
Model.finish turns a canvas picture north up (three quarter turns for Wailing
Caverns: checked against the game's own sheet of the part both show).

The minimap textures are a render from above and are not the ground: rock of
the ceiling shows in them where it hangs over the floor. For the ground
itself use Model.geometry (see tools/wailing_caverns_levels.py).

Needs numpy and Pillow. Fetches from wago.tools and keeps what it fetched
under refs/wmo/.
"""
import io, os, struct, sys, time, urllib.error, urllib.request

import numpy as np
from PIL import Image

from make_abilities import table

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "refs", "minimap")
CACHE = os.path.join(ROOT, "refs", "wmo")
BASE = "https://wago.tools"
PX = 2      # pixels per yard
TILE = 256


def get(file_id, build):
    path = os.path.join(CACHE, build, str(file_id))
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    for wait in (1, 20, 60, 120):   # the site turns away a client that asks too fast
        time.sleep(wait)
        try:
            req = urllib.request.Request(f"{BASE}/api/casc/{file_id}?version={build}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            return data
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    raise SystemExit("wago.tools keeps answering 429 (too many requests): try again later")


def chunks(data, start=0, end=None):
    out, i, end = {}, start, len(data) if end is None else end
    while i + 8 <= end:
        tag, size = data[i:i + 4][::-1].decode("latin1"), struct.unpack("<I", data[i + 4:i + 8])[0]
        out[tag] = data[i + 8:i + 8 + size]
        i += 8 + size
    return out


class Model:
    def __init__(self, build, map_id, turns=3, root=None):
        """root: the model's root file ID, for a model that is not the whole map."""
        self.build, self.turns = build, turns
        if root is None:
            row = next(r for r in table("Map", build) if r["ID"] == str(map_id))
            wdt = chunks(get(row["WdtFileDataID"], build))
            if "MODF" not in wdt or not struct.unpack("<H", wdt["MODF"][56:58])[0] & 0x8:
                raise SystemExit("map %s is not one model given by file ID" % map_id)
            root = struct.unpack("<I", wdt["MODF"][:4])[0]
        root = chunks(get(root, build))
        self.wmo_id, = struct.unpack("<I", root["MOHD"][32:36])
        self.bounds = [struct.unpack("<6f", root["MOGI"][g * 32 + 4:g * 32 + 28]) for g in range(len(root["MOGI"]) // 32)]
        # (GFID lists every chamber's file, then the same again for each coarser copy of the model)
        self.files = struct.unpack("<%dI" % (len(root["GFID"]) // 4), root["GFID"])[:len(self.bounds)]
        self.tiles = [r for r in table("WMOMinimapTexture", build) if r["WMOID"] == str(self.wmo_id)]
        self.x0, self.y0 = min(b[0] for b in self.bounds), min(b[1] for b in self.bounds)
        self._w = int((max(b[3] for b in self.bounds) - self.x0) * PX) + TILE
        self._h = int((max(b[4] for b in self.bounds) - self.y0) * PX) + TILE
        # the canvas is cut to what the minimap draws
        self.left, self.top, right, bottom = self._stitch(None).getbbox()
        self.width, self.height = right - self.left, bottom - self.top

    def _stitch(self, only):
        sheet = Image.new("RGBA", (self._w, self._h))
        for t in self.tiles:
            g = int(t["GroupNum"])
            if only is not None and g != only:
                continue
            b = self.bounds[g]
            tile = Image.open(io.BytesIO(get(t["FileDataID"], self.build))).convert("RGBA")
            sheet.alpha_composite(tile.transpose(Image.FLIP_TOP_BOTTOM),
                                  (int((b[0] - self.x0) * PX) + int(t["BlockX"]) * TILE,
                                   int((b[1] - self.y0) * PX) + int(t["BlockY"]) * TILE))
        return sheet.transpose(Image.FLIP_TOP_BOTTOM)   # the second axis upwards

    def chamber(self, g=None):
        """The minimap of one chamber (or of all), on the canvas."""
        return self._stitch(g).crop((self.left, self.top, self.left + self.width, self.top + self.height))

    def to_canvas(self, x, y):
        """Model coordinates -> canvas pixels."""
        return (x - self.x0) * PX - self.left, self._h - (y - self.y0) * PX - self.top

    def finish(self, img):
        """A canvas picture turned north up."""
        for _ in range(self.turns % 4):
            img = img.transpose(Image.ROTATE_90)
        return img

    def geometry(self, g):
        """A chamber's own shape: (vertices [n, 3], triangles [m, 3], solid [m], liquid).
        solid: the triangle is ground or wall you cannot pass (not mere decoration).
        liquid: None, or (heights [rows + 1, cols + 1], wet [rows, cols], corner x, corner y,
        tile size): a grid of water tiles."""
        data = get(self.files[g], self.build)
        top = chunks(data)
        at = data.index(b"PGOM") + 8
        sub = chunks(data, at + 68, at + len(top["MOGP"]))
        v = np.frombuffer(sub["MOVT"], dtype="<f4").reshape(-1, 3)
        tris = np.frombuffer(sub["MOVI"], dtype="<u2").reshape(-1, 3).astype(np.int64)
        if "MPY2" in sub:
            flags = np.frombuffer(sub["MPY2"], dtype="<u2").reshape(-1, 2)[:, 0]
        else:
            flags = np.frombuffer(sub["MOPY"], dtype="<u1").reshape(-1, 2)[:, 0]
        solid = ((flags & 0x08) != 0) | (((flags & 0x20) != 0) & ((flags & 0x04) == 0))
        liquid = None
        if "MLIQ" in sub:
            q = sub["MLIQ"]
            xv, yv, xt, yt = struct.unpack("<4I", q[:16])
            cx, cy, cz = struct.unpack("<3f", q[16:28])
            verts = np.frombuffer(q[30:30 + xv * yv * 8], dtype="<f4").reshape(yv, xv, 2)[..., 1]
            tiles = np.frombuffer(q[30 + xv * yv * 8:30 + xv * yv * 8 + xt * yt], dtype="<u1").reshape(yt, xt)
            liquid = (verts, (tiles & 0x0F) != 0x0F, cx, cy, 4.1666625)
        return v, tris, solid, liquid


PAGE = 40   # px of empty page left round a single model's picture


def main():
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[2] == "--model":
        build, _, root, degrees, name = sys.argv[1:6]
        model = Model(build, None, turns=0, root=int(root))
        sheet = model.chamber().rotate(float(degrees), Image.BICUBIC, expand=True)
        sheet = sheet.crop(sheet.getbbox())
        high = sheet.height + 2 * PAGE
        wide = max(sheet.width + 2 * PAGE, high * 3 // 2)
        high = max(high, wide * 2 // 3)
        page = Image.new("RGBA", (wide, high))
        page.alpha_composite(sheet, ((wide - sheet.width) // 2, (high - sheet.height) // 2))
        sheet = page
    else:
        build, map_id, name = sys.argv[1:4]
        model = Model(build, map_id)
        sheet = model.finish(model.chamber())
    path = os.path.join(OUT, name + ".png")
    sheet.save(path)
    print(f"{name}: {sheet.width}x{sheet.height} from {len(model.tiles)} textures of {len(model.bounds)} chambers -> {path}")


if __name__ == "__main__":
    main()

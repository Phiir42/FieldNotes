"""Stitches the minimap of an instance that is one big model (a cave, a keep)
into one top-down image under refs/minimap/. Such instances have no minimap
tiles of the usual kind (tools/fetch_minimap.py finds none): the client keeps
a few textures per chamber of the model instead.

    python tools/fetch_wmo_minimap.py <game build> <instance map ID> <name> [quarter turns]
    python tools/fetch_wmo_minimap.py 1.60.1.70862 43 wailing-caverns 3

How it is put together:
  - the map's world file (Map table, WdtFileDataID) names the one model placed
    in it (MODF; its file ID where flag 0x8 is set);
  - the model's root file lists its chambers with their bounds (MOGI) and
    carries its own number (MOHD);
  - the WMOMinimapTexture table lists, for that number, each chamber's
    textures: 256 px squares of 128 yards, counted from the chamber's lowest
    corner, each drawn with its second axis running the other way.
The picture comes out with the model's first axis to the right; quarter turns
(counter-clockwise, default 3) set it north up. Wailing Caverns needs 3: checked
against the game's own sheet of the part both show.

Needs Pillow. Fetches from wago.tools.
"""
import csv, io, os, struct, sys, time, urllib.error, urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "refs", "minimap")
BASE = "https://wago.tools"
PX = 2      # pixels per yard
TILE = 256


def get(url):
    for wait in (0, 20, 60, 120):   # the site turns away a client that asks too fast
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    raise SystemExit("wago.tools keeps answering 429 (too many requests): try again later")


def chunks(data):
    out, i = {}, 0
    while i + 8 <= len(data):
        tag, size = data[i:i + 4][::-1].decode("latin1"), struct.unpack("<I", data[i + 4:i + 8])[0]
        out[tag] = data[i + 8:i + 8 + size]
        i += 8 + size
    return out


def table(name, build):
    return list(csv.DictReader(io.StringIO(get(f"{BASE}/db2/{name}/csv?build={build}").decode("utf-8"))))


def main():
    build, map_id, name = sys.argv[1:4]
    turns = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    row = next(r for r in table("Map", build) if r["ID"] == map_id)
    wdt = chunks(get(f"{BASE}/api/casc/{row['WdtFileDataID']}?version={build}"))
    if "MODF" not in wdt:
        print(f"{name}: the map is not one model")
        return
    root_id, = struct.unpack("<I", wdt["MODF"][:4])
    flags, = struct.unpack("<H", wdt["MODF"][56:58])
    if not flags & 0x8:
        print(f"{name}: the model is given by name, not by file ID")
        return
    root = chunks(get(f"{BASE}/api/casc/{root_id}?version={build}"))
    wmo_id, = struct.unpack("<I", root["MOHD"][32:36])
    bounds = [struct.unpack("<6f", root["MOGI"][g * 32 + 4:g * 32 + 28]) for g in range(len(root["MOGI"]) // 32)]
    tiles = [r for r in table("WMOMinimapTexture", build) if r["WMOID"] == str(wmo_id)]
    if not tiles:
        print(f"{name}: no minimap textures for model {wmo_id}")
        return
    x0, y0 = min(b[0] for b in bounds), min(b[1] for b in bounds)
    w = int((max(b[3] for b in bounds) - x0) * PX) + TILE
    h = int((max(b[4] for b in bounds) - y0) * PX) + TILE
    sheet = Image.new("RGBA", (w, h))
    for t in tiles:
        b = bounds[int(t["GroupNum"])]
        tile = Image.open(io.BytesIO(get(f"{BASE}/api/casc/{t['FileDataID']}?version={build}"))).convert("RGBA")
        sheet.alpha_composite(tile.transpose(Image.FLIP_TOP_BOTTOM),
                              (int((b[0] - x0) * PX) + int(t["BlockX"]) * TILE, int((b[1] - y0) * PX) + int(t["BlockY"]) * TILE))
    sheet = sheet.transpose(Image.FLIP_TOP_BOTTOM)   # the second axis upwards
    sheet = sheet.crop(sheet.getbbox())
    for _ in range(turns % 4):
        sheet = sheet.transpose(Image.ROTATE_90)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    sheet.save(path)
    print(f"{name}: {sheet.width}x{sheet.height} from {len(tiles)} textures of {len(bounds)} chambers -> {path}")


if __name__ == "__main__":
    main()

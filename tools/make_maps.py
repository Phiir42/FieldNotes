"""Builds the journal's map masks and FieldNotes/Maps.lua from the retail
reference maps in refs/ and the area definitions in tools/defs/.

    python tools/make_maps.py                    # masks + Maps.lua
    python tools/make_maps.py --preview          # also refs/preview/<floor>.png
    python tools/make_maps.py --only <slug>      # previews for one dungeon only;
                                                 # writes nothing into the addon

A definition is tools/defs/<name>.py holding MAP = { "instance": the dungeon's
instance map ID (8th return of GetInstanceInfo), "slug": file name stem,
"floors": [floor, ...] }. All coordinates are pixels of the 1002x668 reference
image in refs/ (tools/grid.py draws one with a coordinate grid). A floor has:
  ref      the reference image name in refs/ (without .png)
  uimap    the floor's retail uiMapID, to look up its map tile file IDs
  world    where uimap is registered to another instance than this one (retail's
           remade Scholomance): the uiMapID of the same drawing for this
           instance, whose world bounds place spawns and where you stand
  art      instead of ref and uimap, for a sheet the game does not have: the
           name of a drawn sheet in tools/art/ (without .png, 1002x668, drawn
           on the same parchment). Its art is shipped with the addon.
  frame    for a drawn sheet whose place in the world is known (one stitched
           from the instance's own minimap): the world coordinates of its
           edges, (x at the bottom, y at the right, x at the top, y at the
           left), so that spawn points can be placed on it as on the game's
  name     what the journal calls the sheet where a dungeon has several
           ("Lower caverns"); without it they are the first sheet, the second...
  portal   on a drawn sheet, where the way in is: tools/settle_sheet.py paints
           the game's swirl there (and a skull on each boss pinned in "bosses")
  decor    boxes (left, top, right, bottom) of page decoration that is always
           shown: the title banner and the illustration
  start    seed points of the part visible on arrival (the entrance)
  areas    { "Name": [seed points] }
  aliases  { "Other name": "Name" }
MAP can also hold "unplaced": sub-zone names the game reports in the instance
that no sheet draws (the grounds outside, the city's own name), so the map
page does not list them as halls left off the map.
A name is anything the journal records in the dungeon: a sub-zone, a boss or
a creature fought. Meeting any of an area's names uncovers it. Every drawn
pixel outside the decor boxes belongs to the area with the nearest seed, so
seeds go on the area's rooms and on its label; add seeds to pull a corridor
or label towards the right area.

The addon ships no map art: it draws the game's own map tiles (by file ID)
and only needs to know which part of the sheet each area covers. That part
is a small alpha mask per area, made like this:
  1. The blank parchment is the per-pixel median of every reference map: the
     drawings sit in different places, so the median has none of them.
  2. Whatever differs from the blank on one map is that map's drawing.
  3. Drawing pixels inside a floor's decor boxes, or far from every seed, are
     decoration; the rest go to the area with the nearest seed point.
  4. Each area's share of the drawing is saved as a mask. In game the map
     tiles are shown through it, over the blank parchment.
"""
import glob, importlib.util, json, os, re, sys

import blp

import numpy as np
from PIL import Image, ImageFilter

from fetch_maps import table

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFS = os.path.join(ROOT, "refs")
OUT = os.path.join(ROOT, "FieldNotes", "Maps")
LUA = os.path.join(ROOT, "FieldNotes", "Maps.lua")
W, H = 1002, 668
BLANK = (512, 256)   # the parchment texture, squeezed to a power of two
MASK_SCALE = 0.125   # masks are stored at this fraction of the reference size
THRESHOLD = 26       # colour difference from the blank that counts as drawing
GROW = 9             # px the drawing mask is grown, to keep soft shadows
OVERLAP = 5          # px a piece reaches into its neighbours, so no seam shows
FEATHER = 3          # px blur on piece edges
REACH = 150          # px: drawing further than this from every seed is decoration
BIG = (1536, 1024)   # a painted sheet may be this large (as its painter makes it): the sheet, 1.5 times finer
BIG_TILE = 334       # ...and is then cut into tiles of this many sheet px, each stored 512 px square (3 by 2)
ART_TILE = 512       # other shipped sheets are cut into tiles of this many sheet px...
ART_SCALE = 1        # ...stored at this fraction of that size (the game's own sheets are full size, and the map zooms)


def world_frame(floor, inst, bounds):
    """The stretch of the world a sheet shows, as (x at its bottom edge, y at its right, x at
    its top, y at its left): the game's own for its sheets (UiMapAssignment), or the floor's
    "frame" for a sheet painted from a minimap, whose place in the world is known."""
    return floor.get("frame") or bounds.get((floor.get("world", floor.get("uimap")), inst))


def room_at(pieces, x, y):
    """The area whose piece of the drawing lies under a point of a sheet, or None."""
    at = max(((float(alpha[y - 3:y + 4, x - 3:x + 4].mean()), n) for n, alpha in pieces
              if n not in ("decor", "start")), default=(0, None))
    return at[1] if at[0] > 0.3 else None


def definitions():
    maps = []
    for path in sorted(glob.glob(os.path.join(ROOT, "tools", "defs", "*.py"))):
        spec = importlib.util.spec_from_file_location("mapdef", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        maps.append(module.MAP)
    return maps


def load(name):
    return np.asarray(Image.open(os.path.join(REFS, name + ".png")).convert("RGB")).astype(np.int16)


ART_MASKS = {}  # [art name] = where a settled painting's dungeon is, 0..1
ART_BIG = {}    # [art name] = the sheet as painted, where it is larger than the reference size (BIG)


def enlarge(a, size):
    """A float array (h, w) or (h, w, n) stretched smoothly to size (w, h)."""
    a = np.asarray(a, np.float32)
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a).resize(size, Image.BICUBIC))
    return np.dstack([enlarge(a[..., c], size) for c in range(a.shape[2])])


def carried(big, small):
    """A large painting changed as its picture at the reference size was changed: what all
    the tools work on is the sheet at 1002x668, and what they did to it is laid over the
    large painting, which keeps its finer grain. Untouched spots stay as they are, exactly.
    big: an image; small: an image or array at W x H. -> an image as large as big."""
    big = big.convert("RGB")
    delta = np.asarray(small, np.float32)[..., :3] - np.asarray(big.resize((W, H), Image.LANCZOS)).astype(np.float32)
    delta[np.abs(delta).max(axis=2) <= 1] = 0
    if not delta.any():
        return big
    touched = enlarge((np.abs(delta).max(axis=2) > 0).astype(np.float32), big.size) > 0.02
    a = np.asarray(big).astype(np.float32)
    out = np.where(touched[..., None], a + enlarge(delta, big.size), a)
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8))


def load_art(name, blank):
    """A drawn sheet, with everything but its drawing replaced by the real
    blank parchment so it sits on exactly the same page as the game's sheets."""
    art = Image.open(os.path.join(ROOT, "tools", "art", name + ".png")).convert("RGB")
    if art.size != (W, H):
        ART_BIG[name] = art
        art = art.resize((W, H), Image.LANCZOS)
    art = np.asarray(art).astype(np.int16)
    # a painted sheet settled onto the blank page (tools/settle_sheet.py) says
    # itself where its dungeon is, pale floors included
    known = os.path.join(ROOT, "tools", "art", name + "-mask.png")
    if os.path.exists(known):
        m = np.asarray(Image.open(known).convert("L")).astype(np.float32) / 255
        ART_MASKS[name] = m
        m = m[..., None]
        return (blank * (1 - m) + art * m).astype(np.int16)
    m = (np.abs(art - blank).max(axis=2) > 45).astype(np.float32)
    m = m * (blur(m, 4) > 0.3)
    m = blur(grow(m, 8), 4)[..., None]
    return (blank * (1 - m) + art * m).astype(np.int16)


def art_tiles(img, base, write, big=None):
    """Cut a shipped sheet into square tiles, each saved as the game's own compressed
    texture (blp.py: a sixth of a TGA). -> (texture names, columns, a tile's size in sheet px). big: the sheet as painted, where that is larger than the reference size; it
    is shipped as large, with what was done to the sheet since (img) laid over it."""
    if big is not None and big.size == BIG:
        cols, rows, size = W // BIG_TILE, H // BIG_TILE, BIG[0] * BIG_TILE // W
        sheet = carried(big, np.clip(img, 0, 255))
        names = []
        for r in range(rows):
            for c in range(cols):
                names.append(f"{base}-t{r * cols + c + 1}")
                if write:
                    blp.save(sheet.crop((c * size, r * size, (c + 1) * size, (r + 1) * size)),
                             os.path.join(OUT, names[-1] + ".blp"))
        return names, cols, BIG_TILE
    cols, rows = -(-W // ART_TILE), -(-H // ART_TILE)
    sheet = Image.new("RGB", (cols * ART_TILE, rows * ART_TILE))
    sheet.paste(Image.fromarray(img.astype(np.uint8)), (0, 0))
    size = round(ART_TILE * ART_SCALE)
    names = []
    for r in range(rows):
        for c in range(cols):
            name = f"{base}-t{r * cols + c + 1}"
            names.append(name)
            if write:
                tile = sheet.crop((c * ART_TILE, r * ART_TILE, (c + 1) * ART_TILE, (r + 1) * ART_TILE))
                blp.save(tile.resize((size, size), Image.LANCZOS), os.path.join(OUT, name + ".blp"))
    return names, cols, ART_TILE


def blank_parchment():
    paths = sorted(glob.glob(os.path.join(REFS, "*-[0-9].png")))
    stack = np.stack([np.asarray(Image.open(p).convert("RGB")) for p in paths])
    return np.median(stack, axis=0).astype(np.int16), len(paths)


def grow(mask, px):
    im = Image.fromarray((mask * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.MaxFilter(2 * px + 1))).astype(np.float32) / 255


def blur(mask, px):
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(px))).astype(np.float32) / 255


def pow2(n):
    p = 16
    while p < n:
        p *= 2
    return p


def tiles(ui_map):
    """The floor's map tile file IDs, row by row, and the number of columns."""
    art = next(r["UiMapArtID"] for r in table("UiMapXMapArt") if r["UiMapID"] == str(ui_map))
    rows = [r for r in table("UiMapArtTile") if r["UiMapArtID"] == art and r["LayerIndex"] == "0"]
    rows.sort(key=lambda r: (int(r["RowIndex"]), int(r["ColIndex"])))
    cols = 1 + max(int(r["ColIndex"]) for r in rows)
    return [int(r["FileDataID"]) for r in rows], cols


def split(floor, blank):
    """-> (original RGB, [(key, alpha array)]) with keys 'decor', 'start' or an area name."""
    img = load_art(floor["art"], blank) if "art" in floor else load(floor["ref"])
    drawing = (np.abs(img - blank).max(axis=2) > floor.get("threshold", THRESHOLD)).astype(np.float32)
    drawing = drawing * (blur(drawing, 4) > 0.18)  # drop stray specks of noise
    if floor.get("art") in ART_MASKS:
        drawing = np.maximum(drawing, (ART_MASKS[floor["art"]] > 0.5).astype(np.float32))
    drawing = blur(grow(drawing, GROW), FEATHER)

    decor = np.zeros((H, W), bool)
    for l, t, r, b in floor.get("decor", []):
        decor[t:b, l:r] = True

    names, seeds = [], []
    for name, pts in [("start", floor.get("start", []))] + list(floor["areas"].items()):
        for p in pts:
            names.append(name)
            seeds.append(p)
    ys, xs = np.mgrid[0:H, 0:W]
    best = np.full((H, W), np.inf, np.float32)
    owner = np.zeros((H, W), np.int32)
    for i, (sx, sy) in enumerate(seeds):
        d = (xs - sx) ** 2 + (ys - sy) ** 2
        closer = d < best
        best[closer] = d[closer]
        owner[closer] = i
    owner_name = np.array(names)[owner]
    decor |= best > REACH * REACH

    pieces = [("decor", drawing * decor)]
    for name in dict.fromkeys(names):
        cell = ((owner_name == name) & ~decor).astype(np.float32)
        pieces.append((name, drawing * blur(grow(cell, OVERLAP), FEATHER)))
    return img.astype(np.uint8), pieces


def save_mask(alpha, path):
    """Save the piece's alpha, stretched onto a small power-of-two texture.
    -> ((x, y, w, h) on the sheet, the alpha as the game will see it) or None."""
    rows, cols = np.where(alpha > 0.01)
    if len(rows) == 0:
        return None
    x0, x1 = max(cols.min() - 4, 0), min(cols.max() + 5, W)
    y0, y1 = max(rows.min() - 4, 0), min(rows.max() + 5, H)
    w, h = x1 - x0, y1 - y0
    size = (pow2(round(w * MASK_SCALE)), pow2(round(h * MASK_SCALE)))
    small = Image.fromarray((alpha[y0:y1, x0:x1] * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    if path:
        rgba = Image.new("RGBA", size, (255, 255, 255, 0))
        rgba.putalpha(small)
        rgba.save(path)
    seen = np.zeros((H, W), np.float32)
    seen[y0:y1, x0:x1] = np.asarray(small.resize((w, h), Image.BILINEAR)).astype(np.float32) / 255
    return (x0, y0, w, h), seen


def area_key(name):
    """Same normalisation as ns:AreaKey in the addon."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^the ", "", name.lower()))


_boss_data = None


def boss_points(dungeon, splits):
    """Where each boss stands on the dungeon's sheets -> [[(name, x, y), ...] per floor].

    The Forever client's encounter list names the bosses. A boss is placed from
    its spawn point in the classic database (refs/classicdb/creatures.json, see
    tools/extract_classicdb.py), turned into sheet px with the retail map's
    world bounds (UiMapAssignment). Sheets of one instance overlap (they are
    levels of one building), so which sheet a boss goes on is decided by, in
    order: retail's dungeon journal, which pins a boss to a sheet and a spot;
    an area on a sheet named after the boss; the level whose journal-pinned
    bosses stand at the nearest height; the sheet with a room drawn at that
    spot (splits: each floor's (image, pieces)). A boss with no usable spawn
    sits on the middle seed of the area named after it.

    MAP["bosses"] in a definition overrules all of that, per boss:
    (sheet, x, y) pins it, "Other Boss" puts it where that boss is, None
    leaves it off the map."""
    global _boss_data
    if _boss_data is None:
        from make_abilities import ALIASES, table as forever_table, FOREVER
        spawns = {}
        path = os.path.join(REFS, "classicdb", "creatures.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for c in json.load(f).values():
                    for m, x, y, z in c["spawns"]:
                        spawns.setdefault((area_key(c["name"]), m), (x, y, z))
        bounds = {}
        for r in table("UiMapAssignment"):
            lo_x, lo_y, hi_x, hi_y = (float(r[k]) for k in ("Region_0", "Region_1", "Region_3", "Region_4"))
            if hi_x - lo_x < 20000:  # not the catch-all row
                bounds.setdefault((int(r["UiMapID"]), int(r["MapID"])), (lo_x, lo_y, hi_x, hi_y))
        names = {}
        for r in forever_table("DungeonEncounter", FOREVER):
            names.setdefault(int(r["MapID"]), [])
            if r["Name_lang"] not in names[int(r["MapID"])]:
                names[int(r["MapID"])].append(r["Name_lang"])
        # retail's dungeon journal pins many of the same bosses to a sheet and a spot on it
        journal = {}
        pins = {r["JournalEncounterID"]: r for r in table("JournalEncounterXMapLoc")}
        for r in table("JournalEncounter"):
            pin = pins.get(r["ID"], r)
            if pin["UiMapID"] not in ("", "0"):
                journal.setdefault(area_key(r["Name_lang"]), []).append(
                    (int(pin["UiMapID"]), float(pin["Map_0"]), float(pin["Map_1"])))
        _boss_data = (ALIASES, spawns, bounds, names, journal)
    aliases, spawns, bounds, names, journal = _boss_data
    inst, floors = dungeon["instance"], dungeon["floors"]
    out = [[] for _ in floors]
    sheet_of = {floor.get("uimap"): f for f, floor in enumerate(floors) if floor.get("uimap")}
    todo, heights = [], {}  # heights: [floor] = heights of the bosses the journal pins there
    fixed = dungeon.get("bosses", {})
    guessed = dungeon.setdefault("_guessed", set())  # (floor index, boss): placed from its area, not from data

    def on_drawing(f, x, y):
        return max((float(alpha[y - 4:y + 5, x - 4:x + 5].mean()) for n, alpha in splits[f][1]
                    if n != "decor"), default=0) > 0.3

    def middle(seeds):
        cx, cy = sum(x for x, _ in seeds) / len(seeds), sum(y for _, y in seeds) / len(seeds)
        return min(seeds, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)

    for name in names.get(inst, []):
        if name in fixed:
            if isinstance(fixed[name], tuple):
                f, x, y = fixed[name]
                out[f - 1].append((name, x, y))
            continue
        k = area_key(name)
        spot = next((spawns[(area_key(n), inst)] for n in [name] + aliases.get(name, [])
                     if (area_key(n), inst) in spawns), None)
        pin = next((j for j in journal.get(k, []) if j[0] in sheet_of), None)
        # a pin that lands on bare parchment is for some other version of the dungeon
        if pin and not on_drawing(sheet_of[pin[0]], round(pin[1] * W), round(pin[2] * H)):
            pin = None
        if pin:
            f = sheet_of[pin[0]]
            out[f].append((name, round(pin[1] * W), round(pin[2] * H)))
            if spot:
                heights.setdefault(f, []).append(spot[2])
        else:
            todo.append((name, k, spot))
    for name, k, spot in todo:
        # the sheets with an area this boss uncovers, and that area's first seed
        own = {}
        for f, floor in enumerate(floors):
            target = next((t for a, t in floor.get("aliases", {}).items() if area_key(a) == k), None)
            area = next((a for a in floor["areas"] if area_key(a) == k), target)
            if area in floor["areas"]:
                own[f] = middle(floor["areas"][area])
        placed = None
        if spot:
            hits = {}
            for f, floor in enumerate(floors):
                b = world_frame(floor, inst, bounds)
                if b:
                    x = (b[3] - spot[1]) / (b[3] - b[1]) * W
                    y = (b[2] - spot[0]) / (b[2] - b[0]) * H
                    if 0 < x < W and 0 < y < H:
                        hits[f] = (round(x), round(y))

            def drawn(f):
                x, y = hits[f]
                return max((float(alpha[y - 4:y + 5, x - 4:x + 5].mean()) for n, alpha in splits[f][1]
                            if n != "decor"), default=0)

            f = next((f for f in hits if f in own), None)
            if f is None and not own and hits:
                level = [f for f in hits if f in heights and drawn(f) > 0.3]
                if level:
                    f = min(level, key=lambda f: min(abs(spot[2] - z) for z in heights[f]))
                else:
                    best = max(hits, key=drawn)
                    if drawn(best) > 0.3:
                        f = best
            if f is not None:
                placed = (f, hits[f])
        if not placed and own:
            f = next(iter(own))
            placed = (f, own[f])
            guessed.add((f, name))
        if placed:
            out[placed[0]].append((name, placed[1][0], placed[1][1]))
    # A hub sheet ("hub": True on the floor) shows the whole instance, so every
    # boss is marked on it as well as on its own sheet: at its spawn point if
    # that falls on the drawing, else on the area named after it.
    for f, floor in enumerate(floors):
        if not floor.get("hub"):
            continue
        b = world_frame(floor, inst, bounds)
        for name in names.get(inst, []):
            if any(mark[0] == name for mark in out[f]) or fixed.get(name, 0) is None:
                continue
            k = area_key(name)
            spot = next((spawns[(area_key(n), inst)] for n in [name] + aliases.get(name, [])
                         if (area_key(n), inst) in spawns), None)
            if spot and b:
                x = round((b[3] - spot[1]) / (b[3] - b[1]) * W)
                y = round((b[2] - spot[0]) / (b[2] - b[0]) * H)
                if 0 < x < W and 0 < y < H and on_drawing(f, x, y):
                    out[f].append((name, x, y))
                    continue
            area = next((a for a in floor["areas"] if area_key(a) == k),
                        next((t for a, t in floor.get("aliases", {}).items() if area_key(a) == k), None))
            if area in floor["areas"]:
                x, y = middle(floor["areas"][area])
                out[f].append((name, x, y))
                guessed.add((f, name))
    for name, other in fixed.items():
        if isinstance(other, str):
            for f, marks in enumerate(out):
                spot = next((m for m in marks if m[0] == other), None)
                if spot:
                    marks.append((name, spot[1], spot[2]))
                    break
    # the height each sheet's bosses stand at, which tells the levels of one
    # building apart (see creature_rooms)
    levels = dungeon["_levels"] = {}
    for f, marks in enumerate(out):
        for name, _x, _y in marks:
            spot = next((spawns[(area_key(n), inst)] for n in [name] + aliases.get(name, [])
                         if (area_key(n), inst) in spawns), None)
            if spot:
                levels.setdefault(f, []).append(spot[2])
    return out


def own_paper(img, pieces, blank):
    """A blank for a sheet on paper of its own tone (Wrath's Dalaran sheets are
    lighter than the dungeon sheets the common blank is made from): the sheet
    itself, with its drawing filled in from the paper around it and given the
    common blank's grain, so a hidden part shows the same paper as the rest of
    the page."""
    hide = np.zeros(img.shape[:2], np.float32)
    for name, alpha in pieces:
        if name != "decor":
            hide = np.maximum(hide, alpha)
    hide = (grow((hide > 0.02).astype(np.float32), 6) > 0)
    # paper to take the colour from: not the drawing, the page's burnt edge,
    # nor the decoration (banner, clouds)
    src = img.astype(np.float32)
    inside = np.zeros(hide.shape, bool)
    inside[45:-45, 45:-45] = True
    clean = inside.copy()
    for name, alpha in pieces:
        if name == "decor":
            clean &= alpha < 0.02
    # where a sheet's areas reach over most of the page, paper is also known by
    # its colour: that of a band just inside the page's edge
    band = clean.copy()
    band[110:-110, 110:-110] = False
    tone = np.median(src[band], axis=0)
    like = np.sqrt(((src - tone) ** 2).sum(axis=2)) < 35
    keep = ((clean & ~hide) | (inside & like)).astype(np.float32)
    src = img.astype(np.float32)
    # the paper's colour around each pixel, near where there is paper near,
    # from further off where not, and the page's mean paper where none is in reach
    mean = (src * keep[..., None]).sum(axis=(0, 1)) / max(keep.sum(), 1)
    fill = np.broadcast_to(mean, src.shape).astype(np.float32)
    for r in (250, 120, 50):
        k = np.asarray(Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
        tone = np.dstack([np.asarray(Image.fromarray((src[..., c] * keep).clip(0, 255).astype(np.uint8))
                                     .filter(ImageFilter.GaussianBlur(r))).astype(np.float32) for c in range(3)])
        tone = tone / np.maximum(k, 1e-3)[..., None]
        w = np.clip(k / 0.25, 0, 1)[..., None]
        fill = fill * (1 - w) + tone * w
    grain = blank.astype(np.float32) - np.dstack(
        [np.asarray(Image.fromarray(blank[..., c].astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))).astype(np.float32)
         for c in range(3)])
    soft = blur(hide.astype(np.float32), 6)[..., None]
    out = src * (1 - soft) + (fill + grain) * soft
    return out.clip(0, 255).astype(np.int16)


def lua_piece(tex, box):
    return '{ mask = DIR .. "%s", x = %d, y = %d, w = %d, h = %d }' % ((tex,) + box)


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


HEADER = """-- Dungeon maps. GENERATED by tools/make_maps.py from tools/map_defs.py: edit those.
--
-- The addon ships no map art. It draws the game's own map tiles (the client
-- has them, though it shows no map inside dungeons) through a small mask per
-- area, over blank parchment, so each area's part of the drawing appears when
-- the journal records that area (see CheckArea in Record.lua).
--
-- ns.Maps[instanceID] = { floor, ... }, a floor being
--   tiles  the sheet's map tiles, row by row; cols tiles per row. File IDs of
--          the game's own tiles, or paths of shipped ones for the few sheets
--          the game lacks (then tile = their size in sheet pixels)
--   decor  the title banner and illustration, always shown
--   start  the part visible on arrival (the entrance), if on this floor
--   areas  { [ns:AreaKey(name)] = piece }
--   count  how many different area pieces the floor has
-- A piece is { mask, x, y, w, h }: a mask texture and its place on the
-- %dx%d sheet.
local _, ns = ...

local DIR = "Interface\\\\AddOns\\\\FieldNotes\\\\Maps\\\\"
ns.MAP_REF_W, ns.MAP_REF_H, ns.MAP_TILE = %d, %d, 256
ns.MAP_BLANK = DIR .. "parchment"

-- Area names are matched ignoring case, punctuation and a leading "The".
function ns:AreaKey(name)
	return (name:lower():gsub("^the ", ""):gsub("[^%%w]", ""))
end

local function key(name) return ns:AreaKey(name) end

ns.Maps = {}
""" % (W, H, W, H)


_creature_spawns = None
ROOM_SHARE = 0.10  # a room counts as a creature's if this share of its spawn points are in it


def creature_rooms(dungeon, splits, per_sheet=False):
    """Where each creature named in a one-road definition really stands, from
    its spawn points in the classic database (boss_points must have run).

    On a one-road map, meeting a creature uncovers its room and every room
    before it, so a creature must be filed under the EARLIEST room it lives in
    or the map is uncovered too soon. Returns {floor index: [(name, n or None)]}:
    the room number the name should point at on that floor, None to take the
    name off that floor. Names the database knows nothing of are left alone.

    per_sheet: for dungeons whose sheets are roads of their own ("path":
    "sheets" with "creatures": "auto"): the earliest room on each sheet the
    creature stands on. Where sheets are levels lying over one another, a
    spawn point that falls on the drawing of several is on the one whose
    bosses stand nearest its height. With "in_order": True the sheets are met
    one after another, so a creature living on several (by its spawn points
    or by the definition) is met first on the earliest, and filed there only:
    otherwise meeting it would uncover a level not yet reached.
    """
    global _creature_spawns
    inst, floors = dungeon["instance"], dungeon["floors"]
    if _creature_spawns is None:
        path = os.path.join(ROOT, "refs", "classicdb", "creatures.json")
        _creature_spawns = {}
        if os.path.exists(path):
            for c in json.load(open(path, encoding="utf-8")).values():
                for sp in c.get("spawns", []):
                    _creature_spawns.setdefault((area_key(c["name"]), sp[0]), []).append(sp)
    aliases, _, bounds, names, _ = _boss_data
    bosses = {area_key(n) for n in names.get(inst, [])}
    for n in names.get(inst, []):
        bosses.update(area_key(a) for a in aliases.get(n, []))
    order = [list(f["areas"]) for f in floors]
    hubs = {f for f, floor in enumerate(floors) if floor.get("hub")}
    levels = dungeon.get("_levels", {})

    def road_of(f, n):
        name = order[f][n - 1]
        return next((i for i, r in enumerate(floors[f].get("roads", [])) if name in r), None)

    def level_of(mine, z):
        # A point on the drawing of several levels is on the level whose bosses
        # stand nearest its height; a hub sheet, showing the whole place, keeps
        # it as well. Where a level's height is unknown, every sheet keeps it.
        # Where a hub sheet splits the place into roads (Naxxramas' quarters),
        # a point the hub puts on one road is not on another road's sheet,
        # though that sheet's drawing reaches over it at its edge.
        hub = next((h for h in mine if h[0] in hubs and road_of(*h) is not None), None)
        if hub:
            road = floors[hub[0]]["roads"][road_of(*hub)]
            mine = [h for h in mine if h[0] in hubs or order[h[0]][h[1] - 1] in road]
        flat = [h for h in mine if h[0] not in hubs]
        if len(flat) < 2 or not all(h[0] in levels for h in flat):
            return mine
        near = min(flat, key=lambda h: (min(abs(z - bz) for bz in levels[h[0]]), h[0]))
        return [h for h in mine if h[0] in hubs] + [near]

    def rooms(pts):
        hits = {}
        for _, wx, wy, z in pts:
            mine = []
            for f, floor in enumerate(floors):
                b = world_frame(floor, inst, bounds)
                if not b:
                    continue
                x = round((b[3] - wy) / (b[3] - b[1]) * W)
                y = round((b[2] - wx) / (b[2] - b[0]) * H)
                if not (3 < x < W - 3 and 3 < y < H - 3):
                    continue
                best = max(((float(a[y - 3:y + 4, x - 3:x + 4].mean()), n) for n, a in splits[f][1]
                            if n in floor["areas"]), default=(0, None))
                if best[0] > 0.3:
                    mine.append((f, order[f].index(best[1]) + 1))
            if per_sheet:
                mine = level_of(mine, z)
            for k in mine:
                hits[k] = hits.get(k, 0) + 1
        return hits

    out = {f: [] for f in range(len(floors))}
    done = set()
    for f, floor in enumerate(floors):
        for name in list(floor["areas"]) + list(floor.get("aliases", {})):
            k = area_key(name)
            pts = _creature_spawns.get((k, inst))
            if k in done or k in bosses or not pts:
                continue
            done.add(k)
            hits = rooms(pts)
            total = sum(hits.values())
            real = sorted(r for r, v in hits.items() if v >= max(1, ROOM_SHARE * total))
            if not real:
                continue
            first = real[0]
            # Only ever earlier than the definition says, never later: where
            # levels lie over one another (a ship's decks) a spawn point can
            # fall on a later room than the creature is really met in.
            said = None
            for g, other in enumerate(floors):
                keyed = next((a for a in other["areas"] if area_key(a) == k),
                             next((t for a, t in other.get("aliases", {}).items() if area_key(a) == k), None))
                if keyed in other["areas"]:
                    said = (g, order[g].index(keyed) + 1)
                    break
            if said and said <= first and not per_sheet:
                continue
            want = {first[0]: first[1]}
            if per_sheet:
                want = {}
                for g in range(len(floors)):
                    here = sum(v for r, v in hits.items() if r[0] == g)
                    mine = sorted(r[1] for r, v in hits.items() if r[0] == g and v >= max(1, ROOM_SHARE * here))
                    if mine:
                        keyed = next((a for a in floors[g]["areas"] if area_key(a) == k),
                                     next((t for a, t in floors[g].get("aliases", {}).items() if area_key(a) == k), None))
                        was = order[g].index(keyed) + 1 if keyed in floors[g]["areas"] else None
                        want[g] = min(mine[0], was) if was else mine[0]
                # Off a sheet the definition puts it on only when its points are
                # on another (non-hub) sheet: points that merely miss a sheet's
                # drawing at its edge say nothing; a hub, the whole place, keeps it.
                elsewhere = any(r[0] not in hubs for r in hits)
                for g in range(len(floors)):
                    keyed = next((a for a in floors[g]["areas"] if area_key(a) == k),
                                 next((t for a, t in floors[g].get("aliases", {}).items() if area_key(a) == k), None))
                    if g not in want and keyed in floors[g]["areas"] and (g in hubs or not elsewhere):
                        want[g] = order[g].index(keyed) + 1
                if dungeon.get("in_order"):
                    for g in range(len(floors)):
                        keyed = next((a for a in floors[g]["areas"] if area_key(a) == k),
                                     next((t for a, t in floors[g].get("aliases", {}).items() if area_key(a) == k), None))
                        if keyed in floors[g]["areas"]:
                            want.setdefault(g, order[g].index(keyed) + 1)
                    if want:
                        first_sheet = min(want)
                        want = {first_sheet: want[first_sheet]}
            # A later sheet too, only when the earlier one ends in the same room
            # (the room drawn on both): otherwise finding it "on the later
            # sheet" would wrongly complete the earlier one.
            elif all(r[1] == len(order[r[0]]) for r in real if r[0] == first[0]):
                for r in real:
                    want.setdefault(r[0], r[1])
            for g, other in enumerate(floors):
                keyed = next((a for a in other["areas"] if area_key(a) == k),
                             next((t for a, t in other.get("aliases", {}).items() if area_key(a) == k), None))
                now = order[g].index(keyed) + 1 if keyed in other["areas"] else None
                if want.get(g) != now:
                    out[g].append((name, want.get(g)))
    return out


MOSTLY = 0.8  # an unnamed creature is filed only where this share of its spawn points lie
NOT_MET = ("Trigger", "Spell Marker", "Generator", "Dummy", "Target", "Spawner", "Bunny",
           "The Lich King", "The Master's Eye", "Arcane Feedback")


def unnamed_rooms(dungeon, splits):
    """Rooms for the hostile creatures of an instance that its definition does
    not name at all (Anvilrage Reservists, Druids of the Fang): from their
    spawn points (classic database), so meeting them uncovers where they live.
    Cautious, since a wrong room uncovers the map early: a spawn point that
    falls on the drawing of more than one sheet counts for none; a creature is
    filed only when MOSTLY of its points are on one sheet, and there under the
    earliest room it really lives in on a one-road sheet, else only under a
    room that holds MOSTLY of them. Critters, friendly folk (NPC flags) and
    triggers are left out. -> {floor index: [(name, room number)]}"""
    path = os.path.join(ROOT, "refs", "classicdb", "creatures.json")
    if not os.path.exists(path):
        return {}
    inst, floors = dungeon["instance"], dungeon["floors"]
    bounds = _boss_data[2]
    named = set()
    for floor in floors:
        named |= {area_key(a) for a in floor["areas"]} | {area_key(a) for a in floor.get("aliases", {})}
    named |= {area_key(n) for n in dungeon.get("bosses", {})}
    named |= {area_key(n) for n in _boss_data[3].get(inst, [])}
    order = [list(f["areas"]) for f in floors]
    out, seen = {}, set()
    for c in json.load(open(path, encoding="utf-8")).values():
        name = c["name"]
        k = area_key(name or "")
        if (not name or k in named or k in seen or c.get("npc") or c.get("type") == 8 or not c.get("lo")
                or any(w in name for w in NOT_MET)):
            continue
        pts = [sp for sp in c["spawns"] if sp[0] == inst]
        if not pts:
            continue
        seen.add(k)
        hits = []  # (sheet, room number) per spawn point that lands on one sheet only
        for _, wx, wy, _z in pts:
            mine = []
            for f, floor in enumerate(floors):
                b = world_frame(floor, inst, bounds)
                if not b:
                    continue
                x = round((b[3] - wy) / (b[3] - b[1]) * W)
                y = round((b[2] - wx) / (b[2] - b[0]) * H)
                if not (3 < x < W - 3 and 3 < y < H - 3):
                    continue
                best = max(((float(a[y - 3:y + 4, x - 3:x + 4].mean()), n) for n, a in splits[f][1]
                            if n in floor["areas"]), default=(0, None))
                if best[0] > 0.3:
                    mine.append((f, order[f].index(best[1]) + 1))
            if len(mine) == 1:
                hits.append(mine[0])
        if not hits:
            continue
        sheets = {}
        for f, _ in hits:
            sheets[f] = sheets.get(f, 0) + 1
        f, n = max(sheets.items(), key=lambda s: s[1])
        if n < MOSTLY * len(pts):
            continue
        rooms = {}
        for g, r in hits:
            if g == f:
                rooms[r] = rooms.get(r, 0) + 1
        if dungeon.get("path") and not floors[f].get("roads"):
            room = min(r for r, v in rooms.items() if v >= max(1, ROOM_SHARE * n))
        else:
            r, v = max(rooms.items(), key=lambda x: x[1])
            if v < MOSTLY * n:
                continue
            room = r
        out.setdefault(f, []).append((name, room))
    return out


_quest_spots = None


def quest_places(dungeon, splits):
    """Where the things quests send you to stand on each sheet: creatures to
    kill or loot and chests to open, from their spawn points
    (refs/classicdb/quest_spots.json, written by make_quests.py; boss_points
    must have run). -> [ {name: [(x, y), ...]} per floor ]. A thing that may be
    in one of a few places (a boss with several possible spots) is given every
    one of them, on every sheet; one that stands all over (the trash of a
    wing) only the middle one on the sheet that holds most of them."""
    global _quest_spots
    if _quest_spots is None:
        path = os.path.join(ROOT, "refs", "classicdb", "quest_spots.json")
        _quest_spots = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    inst, floors = dungeon["instance"], dungeon["floors"]
    bounds = _boss_data[2]
    out = [{} for _ in floors]
    for name, pts in _quest_spots.get(str(inst), {}).items():
        hits = []  # per point: the sheets it falls on the drawing of, as (f, x, y)
        for wx, wy, _z in pts:
            mine = []
            near = None  # a point just off the drawing (a ledge, a pool): the sheet whose drawing is closest
            hit = False
            for f, floor in enumerate(floors):
                b = world_frame(floor, inst, bounds)
                if not b:
                    continue
                x = round((b[3] - wy) / (b[3] - b[1]) * W)
                y = round((b[2] - wx) / (b[2] - b[0]) * H)
                if not (3 < x < W - 3 and 3 < y < H - 3):
                    continue
                drawn = max((float(a[y - 3:y + 4, x - 3:x + 4].mean()) for n, a in splits[f][1]
                             if n != "decor"), default=0)
                if drawn > 0.3:
                    mine.append((f, x, y))
                    hit = True
                    continue
                around = max((float(a[max(0, y - 30):y + 31, max(0, x - 30):x + 31].mean()) for n, a in splits[f][1]
                              if n != "decor"), default=0)
                if around > 0.05 and (near is None or around > near[0]):
                    near = (around, f, x, y)
            if not hit and near:
                mine.append(near[1:])
            if mine:
                hits.append(mine)
        # Sheets lie over one another, so a point can fall on several: each
        # point goes to one sheet, the one that holds most of the name's points.
        count = {}
        for mine in hits:
            for f, _x, _y in mine:
                count[f] = count.get(f, 0) + 1
        on = {}
        for mine in hits:
            f, x, y = max(mine, key=lambda h: (count[h[0]], -h[0]))
            on.setdefault(f, []).append((x, y))
        if not on:
            continue
        # points a step apart are one place
        apart = {}
        for f, here in on.items():
            for x, y in here:
                if not any(abs(x - px) < 25 and abs(y - py) < 25 for px, py in apart.setdefault(f, [])):
                    apart[f].append((x, y))
        if sum(len(v) for v in apart.values()) <= 5:
            for f, here in apart.items():
                out[f][name] = here
        else:
            f = max(on, key=lambda k: len(on[k]))
            here = sorted(on[f])
            out[f][name] = [here[len(here) // 2]]
    return out


def main():
    preview = "--preview" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    write = not only
    blank, count = blank_parchment()
    if write:
        os.makedirs(OUT, exist_ok=True)
        for old in glob.glob(os.path.join(OUT, "*.tga")) + glob.glob(os.path.join(OUT, "*.blp")):
            os.remove(old)
        Image.fromarray(blank.astype(np.uint8)).resize(BLANK, Image.LANCZOS).save(os.path.join(OUT, "parchment.tga"))
        print(f"parchment.tga from {count} reference maps")

    out = [HEADER]
    for dungeon in definitions():
        slug = dungeon["slug"]
        if only and slug != only:
            continue
        out.append("-- " + slug)
        out.append("ns.Maps[%d] = {}" % dungeon["instance"])
        if dungeon.get("unplaced"):
            # sub-zones the game names here that no sheet draws: not listed as left off the map
            out.append("ns.Maps[%d].unplaced = { %s }" % (dungeon["instance"], ", ".join(
                '[key("%s")] = true' % n.replace('"', '\\"') for n in dungeon["unplaced"])))
        splits, papers = [], []
        for floor in dungeon["floors"]:
            img, pieces = split(floor, blank)
            paper = blank
            if floor.get("paper"):
                # the drawing is told from the sheet's own paper, not the common
                # blank: found once roughly, then again against the paper so found
                paper = own_paper(img, pieces, blank)
                img, pieces = split(floor, paper)
                paper = own_paper(img, pieces, blank)
            splits.append((img, pieces))
            papers.append(paper)
        bosses = boss_points(dungeon, splits)
        places = quest_places(dungeon, splits)
        moved = {}
        if dungeon.get("path") is True:
            moved = creature_rooms(dungeon, splits)
        elif dungeon.get("creatures") == "auto":
            moved = creature_rooms(dungeon, splits, per_sheet=True)
        moved = {f: list(v) for f, v in moved.items()}
        for f, found in unnamed_rooms(dungeon, splits).items():
            moved.setdefault(f, []).extend(found)
        for f, floor in enumerate(dungeon["floors"], 1):
            floor["bosses"] = bosses[f - 1]
            img, pieces = splits[f - 1]
            base = f"{slug}-{f}"
            out.append("do")
            if "art" in floor:
                ids, cols, tile = art_tiles(img, base, write, ART_BIG.get(floor["art"]))
                for stale in range(len(ids) + 1, 7):      # (a sheet that had more tiles before)
                    path = os.path.join(OUT, "%s-t%d.blp" % (base, stale))
                    if write and os.path.exists(path):
                        os.remove(path)
                out.append("\tlocal floor = { cols = %d, tile = %d, tiles = { %s }, areas = {}, count = 0 }"
                           % (cols, tile, ", ".join('DIR .. "%s"' % n for n in ids)))
            else:
                ids, cols = tiles(floor["uimap"])
                out.append("\tlocal floor = { cols = %d, tiles = { %s }, areas = {}, count = 0 }"
                           % (cols, ", ".join(map(str, ids))))
                # the game's map of this sheet: where you stood, read in game, is placed by it
                out.append("\tfloor.uimap = %d" % floor.get("world", floor["uimap"]))
            if floor.get("name"):
                out.append("	floor.name = %s" % lua_str(floor["name"]))
            paper = papers[f - 1]
            if floor.get("paper"):
                if write:
                    Image.fromarray(paper.astype(np.uint8)).resize(BLANK, Image.LANCZOS).save(
                        os.path.join(OUT, base + "-paper.tga"))
                out.append('\tfloor.blank = DIR .. "%s-paper"' % base)
            n, seen, numbers = 0, [], {}
            for name, alpha in pieces:
                special = name in ("decor", "start")
                if not special:
                    n += 1
                tex = f"{base}-{name}" if special else f"{base}-{n:02d}"
                saved = save_mask(alpha, os.path.join(OUT, tex + ".tga") if write else None)
                if not saved:
                    if not special:
                        print("  !! no drawing found for", name)
                    continue
                box, as_seen = saved
                seen.append((name, as_seen))
                if special:
                    out.append("\tfloor.%s = %s" % (name, lua_piece(tex, box)))
                    continue
                out.append("\tfloor.areas[key(%s)] = %s" % (lua_str(name), lua_piece(tex, box)))
                out.append("\tfloor.areas[key(%s)].n = %d" % (lua_str(name), n))
                # also under its number, so it stays reachable if its name is given to another piece
                out.append("\tfloor.areas[\"#%d\"] = floor.areas[key(%s)]" % (n, lua_str(name)))
                numbers[name] = n
                road = next((i for i, r in enumerate(floor.get("roads", []), 1) if name in r), 1)
                if road > 1:
                    out.append("\tfloor.areas[key(%s)].g = %d" % (lua_str(name), road))
                out.append("\tfloor.count = floor.count + 1")
                for alias, target in floor.get("aliases", {}).items():
                    if target == name:
                        out.append("\tfloor.areas[key(%s)] = floor.areas[key(%s)]" % (lua_str(alias), lua_str(name)))
            for alias, target in floor.get("aliases", {}).items():
                if target not in floor["areas"]:
                    print(f"  !! alias {alias!r} points at unknown area {target!r}")
            # One-road dungeons: creatures are filed under the earliest room they
            # really stand in (see creature_rooms), whatever the definition says.
            for name, room in moved.get(f - 1, ()):
                if room and room in numbers.values():
                    out.append("	floor.areas[key(%s)] = floor.areas[\"#%d\"]" % (lua_str(name), room))
                    print(f"  {name}: filed under room {room}")
                else:
                    out.append("	floor.areas[key(%s)] = nil" % lua_str(name))
                    print(f"  {name}: taken off sheet {f}")
            # A boss uncovers the room it stands in, whatever the definition
            # guessed: where a boss is known from data, its name is pointed at
            # the piece under its mark.
            keys = {area_key(a): a for a in floor["areas"]}
            keys.update({area_key(a): t for a, t in floor.get("aliases", {}).items()})
            for name, x, y in floor["bosses"]:
                if (f - 1, name) in dungeon.get("_guessed", ()):
                    continue
                room = room_at(pieces, x, y)
                if room and keys.get(area_key(name)) != room:
                    was = keys.get(area_key(name))
                    # (a disagreement is a fault in the definition: tools/check_boss_rooms.py)
                    print(f"  {'!! ' if was else ''}{name}: uncovers {room!r}" + (f" (definition said {was!r})" if was else ""))
                    out.append("\tfloor.areas[key(%s)] = floor.areas[\"#%d\"]" % (lua_str(name), numbers[room]))
            if floor["bosses"]:
                out.append("\tfloor.bosses = { %s }" % ", ".join(
                    "{ name = %s, x = %d, y = %d }" % (lua_str(n), x, y) for n, x, y in floor["bosses"]))
            if places[f - 1]:
                # where quests lead: a creature's or a chest's own spot, for the map's quest marks
                out.append("\tfloor.places = { %s }" % ", ".join(
                    "[key(%s)] = { %s }" % (lua_str(n), ", ".join("{ %d, %d }" % p for p in pts))
                    for n, pts in sorted(places[f - 1].items())))
            if dungeon.get("path"):
                out.append("\tfloor.path = true")
                if dungeon["path"] == "sheets":
                    out.append("\tfloor.alone = true")
            out.append("\tns.Maps[%d][%d] = floor" % (dungeon["instance"], f))
            out.append("end")
            print(f"{base}: {n} areas, {len(ids)} tiles")
            if preview or only:
                write_preview(base, img, paper, seen)
                write_cells(base, img, floor, seen)
    if not write:
        return
    with open(LUA, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")
    files = glob.glob(os.path.join(OUT, "*.tga")) + glob.glob(os.path.join(OUT, "*.blp"))
    print(f"wrote Maps.lua and {len(files)} textures, {sum(map(os.path.getsize, files)) / 1e6:.2f} MB")


def write_cells(base, img, floor, pieces):
    """refs/preview/<base>-cells.png: the reference with every piece tinted its
    own colour and each seed marked with its area's number (listed top left)."""
    from PIL import ImageDraw
    rng = np.random.default_rng(7)
    canvas = img.astype(np.float32)
    names = [n for n, _ in pieces]
    colours = {n: rng.integers(40, 256, 3) for n in names}
    colours["decor"] = np.array([90, 90, 90])
    for name, alpha in pieces:
        a = alpha[..., None] * 0.55
        canvas = canvas * (1 - a) + colours[name] * a
    im = Image.fromarray(canvas.astype(np.uint8))
    d = ImageDraw.Draw(im)
    order = [n for n in names if n != "decor"]
    seeds = [("start", floor.get("start", []))] + list(floor["areas"].items())
    for name, pts in seeds:
        if name not in order:
            continue
        num = str(order.index(name))
        for x, y in pts:
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(255, 255, 255), outline=(0, 0, 0))
            d.text((x + 5, y - 6), num, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    for name, x, y in floor.get("bosses", []):
        d.line((x - 7, y - 7, x + 7, y + 7), fill=(255, 0, 0), width=3)
        d.line((x - 7, y + 7, x + 7, y - 7), fill=(255, 0, 0), width=3)
        d.text((x + 9, y - 6), name, fill=(255, 60, 60), stroke_width=2, stroke_fill=(0, 0, 0))
    for i, name in enumerate(order):
        d.text((8, 6 + i * 13), f"{i} {name}", fill=tuple(int(c) for c in colours[name]),
               stroke_width=2, stroke_fill=(0, 0, 0))
    os.makedirs(os.path.join(REFS, "preview"), exist_ok=True)
    im.save(os.path.join(REFS, "preview", base + "-cells.png"))


def compose(img, blank, pieces, shown):
    canvas = blank.astype(np.float32)
    for name, alpha in pieces:
        if name in shown:
            a = alpha[..., None]
            canvas = canvas * (1 - a) + img.astype(np.float32) * a
    return Image.fromarray(canvas.astype(np.uint8))


def write_preview(base, img, blank, pieces):
    """Three stages side by side: arrival, half explored, every area found
    (still drawn through the masks; in game the last stage shows the plain tiles)."""
    names = [n for n, _ in pieces if n not in ("decor", "start")]
    stages = [{"decor", "start"}, {"decor", "start", *names[: (len(names) + 1) // 2]}, {"decor", "start", *names}]
    sheet = Image.new("RGB", (W * 3 + 24, H), "white")
    for i, shown in enumerate(stages):
        sheet.paste(compose(img, blank, pieces, shown), (i * (W + 12), 0))
    os.makedirs(os.path.join(REFS, "preview"), exist_ok=True)
    sheet.save(os.path.join(REFS, "preview", base + ".png"))


if __name__ == "__main__":
    main()

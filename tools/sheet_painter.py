"""The Cartographer's Desk: a sheet painter in the browser. Draw or correct a
painted sheet's layout by hand over the game's own data, have it painted,
touch the painting up, set its marks and names, and build it into the addon.

    python tools/sheet_painter.py [slug]          (opens http://127.0.0.1:8766/)

A painted sheet (tools/codex_sheet.py) is made in steps, and the desk has one
bench for each:
  Trace      layers to draw over: the game's minimap of the place, its ground
             by height (tools/wailing_caverns_levels.py), the classic
             database's spawn points, and any picture you drop on the page
             (a screenshot, another map) as a reference you can move and size.
  Underpaint the layout: what is floor, rock, water and edge. Brushes, fill,
             lines and shapes by kind; "Tidy" draws the wall round the floor
             for you. Saved to tools/art/layout/<slug>.png, which the painter
             (Codex) then works from instead of the layout drawn from the
             game's files. A sheet with no layout starts from an empty page.
  Paint      Codex's painting (tools/art/raw/<slug>.png): "Repaint" makes a
             new one from the underpainting, and with a part marked out
             (the Part tool) only that part is painted again and set into the
             painting; "Check" shows where a painting is off its underpainting
             and "Put right" mends those spots; brush, clone stamp and soften
             for the rest.
  Finish     the sheet on the journal's parchment (tools/art/<slug>.png) with
             its marks: drag the bosses' skulls and the way in, write names on
             it. Skulls and the way in are saved into the dungeon's definition
             (tools/defs/), names beside the layout (tools/art/layout/
             <slug>.json). "Build and install" puts it in the game.

What each area of a sheet covers is the map editor's (tools/map_editor.py).
Needs refs/ (see make_maps.py), numpy and Pillow.
"""
import base64, contextlib, glob, http.server, io, json, os, re, subprocess, sys, threading, urllib.parse, webbrowser

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codex_sheet
import make_maps
import map_editor
import wailing_caverns_levels as levels

ROOT = codex_sheet.ROOT
PORT = 8766
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sheet_painter.html")
ART = os.path.join(ROOT, "tools", "art")
W, H = codex_sheet.W, codex_sheet.H
GREY = (110, 110, 110)
BAND = 11          # px of wall "Tidy" draws round the ground
job = {"running": None, "log": [], "ok": None}


def sheets():
    """Every painted sheet: {slug: the minimap it is a part of, or None}."""
    out = {}
    for path in sorted(glob.glob(os.path.join(ART, "*.png"))):
        slug = os.path.basename(path)[:-4]
        if slug.endswith("-mask"):
            continue
        base = next((b for b in (slug, slug.rsplit("-", 1)[0]) if slug in codex_sheet.CROPS
                     and os.path.exists(os.path.join(ROOT, "refs", "minimap", b + ".png"))
                     and not (b == slug and codex_sheet.about(slug)[2])), None)
        out[slug] = base
    return out


def floor_of(slug):
    """(the dungeon's definition, the number of the floor drawn on this sheet) or (None, None)."""
    for dungeon in make_maps.definitions():
        for f, floor in enumerate(dungeon["floors"], 1):
            if floor.get("art") == slug:
                return dungeon, f
    return None, None


def spawns(dungeon, floor):
    """[[name, x, y, height]]: the classic database's spawn points on the sheet."""
    path = os.path.join(ROOT, "refs", "classicdb", "creatures.json")
    if "frame" not in floor or not os.path.exists(path):
        return []
    b = floor["frame"]
    out = []
    for c in json.load(open(path, encoding="utf-8")).values():
        for sp in c.get("spawns", []):
            if sp[0] == dungeon["instance"]:
                x, y = (b[3] - sp[2]) / (b[3] - b[1]) * W, (b[2] - sp[1]) / (b[2] - b[0]) * H
                if 0 <= x < W and 0 <= y < H:
                    out.append([c["name"], round(x, 1), round(y, 1), round(sp[3])])
    return out


def info(slug):
    dungeon, f = floor_of(slug)
    out = {
        "slug": slug, "width": W, "height": H, "spawns": [], "bosses": [], "portal": None, "frame": None,
        "undo_part": os.path.exists(before_part(slug)),
        "dungeon": dungeon and dungeon["slug"], "hand": codex_sheet.by_hand(slug), "extras": codex_sheet.extras(slug),
        "about": dict(zip(("what", "styles", "ground"), codex_sheet.about(slug))),
        "styles": sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ROOT, "refs", "*.png"))),
        "kinds": {"floor, high": levels.HIGH, "floor, low": levels.LOW, "rock": levels.WALL, "edge line": levels.LINE,
                  "water": levels.WATER, "nothing": GREY},
    }
    if dungeon:
        floor = dungeon["floors"][f - 1]
        pins = dungeon.get("bosses", {})
        seen = {}
        for name, x, y in map_editor.shipped_bosses(dungeon["instance"]).get(f, []):
            seen[name] = [name, x, y]
        for name, pin in pins.items():
            if isinstance(pin, tuple) and pin[0] == f:
                seen[name] = [name, pin[1], pin[2]]
        out.update(spawns=spawns(dungeon, floor), bosses=list(seen.values()), frame=floor.get("frame"),
                   portal=list(floor["portal"]) if "portal" in floor else None)
    return out


def png(img):
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def from_url(data_url):
    img = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
    if img.size != (W, H):
        raise ValueError("the picture is %dx%d, not %dx%d" % (*img.size, W, H))
    return img


def to_url(img):
    return "data:image/png;base64," + base64.b64encode(png(img)).decode("ascii")


def picture(slug, layer):
    """A layer as PNG bytes, or None where there is none."""
    base = sheets().get(slug)
    if layer == "layout":
        if not codex_sheet.by_hand(slug) and not (codex_sheet.about(slug)[2] and slug in codex_sheet.CROPS
                                                  and os.path.exists(os.path.join(ROOT, "refs", "minimap", slug + ".png"))):
            return None
        return png(Image.open(codex_sheet.layout(slug)))
    if layer == "minimap":
        return png(codex_sheet.cropped(base, slug)) if base else None
    if layer == "heights":
        if slug not in codex_sheet.CROPS or not os.path.exists(os.path.join(ROOT, "refs", "minimap", slug + "-heights.png")):
            return None
        return png(codex_sheet.cropped(slug + "-heights", slug))
    path = os.path.join(ART, "raw", slug + ".png") if layer == "painting" else os.path.join(ART, slug + ".png")
    if not os.path.exists(path):
        return None
    return png(Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS))


def onto(path, img):
    """The painting to save: the desk works on it at the sheet's size, and where the one kept
    is larger (as Codex painted it), what was changed is laid over that one."""
    if os.path.exists(path):
        kept = Image.open(path).convert("RGB")
        if kept.size != (W, H):
            return make_maps.carried(kept, img)
    return img


def keep(slug, layer, data_url):
    img = from_url(data_url)
    if layer == "layout":
        os.makedirs(codex_sheet.HAND, exist_ok=True)
        path = os.path.join(codex_sheet.HAND, slug + ".png")
    else:
        path = os.path.join(ART, "raw", slug + ".png")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img = onto(path, img)
    img.save(path)
    return "Saved " + os.path.relpath(path, ROOT).replace("\\", "/")


def keep_extras(slug, extras):
    clean = {}
    if extras.get("labels"):
        clean["labels"] = [{"text": str(l["text"])[:60], "x": int(l["x"]), "y": int(l["y"]), "size": int(l.get("size", 11))}
                           for l in extras["labels"] if str(l.get("text", "")).strip()]
    if str(extras.get("what", "")).strip():
        clean["what"] = str(extras["what"]).strip()[:600]
    known = {os.path.basename(p)[:-4] for p in glob.glob(os.path.join(ROOT, "refs", "*.png"))}
    if extras.get("styles"):
        clean["styles"] = [s for s in extras["styles"] if s in known][:5]
    os.makedirs(codex_sheet.HAND, exist_ok=True)
    path = os.path.join(codex_sheet.HAND, slug + ".json")
    if clean:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(clean, f, indent=1, ensure_ascii=False)
    elif os.path.exists(path):
        os.remove(path)
    return clean


def with_portal(text, slug, portal):
    """A definition's source with the sheet's "portal" set (or taken out, portal None)."""
    at = re.search(r"""(['"])art\1: (['"])%s\2,[^\n]*\n""" % re.escape(slug), text)
    if not at:
        raise ValueError("no floor with this sheet in the definition")
    q = at.group(1)
    rest = text[at.end():]
    end = re.search(r"""['"]art['"]: """, rest)
    block = rest[:end.start()] if end else rest
    line = re.search(r"""^[ \t]*['"]portal['"]: \([^)]*\),[^\n]*\n""", block, re.M)
    if portal is None:
        return text[:at.end()] + block[:line.start()] + block[line.end():] + rest[len(block):] if line else text
    nl = "\r\n" if at.group(0).endswith("\r\n") else "\n"
    indent = re.match(r"[ \t]*", line.group(0) if line else rest).group(0)   # as the key after it
    new = "%s%sportal%s: (%d, %d)," % (indent, q, q, portal[0], portal[1])
    if line:
        note = re.search(r"\),[ \t]*(#[^\r\n]*)?", line.group(0)).group(1)   # (its comment stays)
        return (text[:at.end()] + block[:line.start()] + new + ("  " + note if note else "") + nl
                + block[line.end():] + rest[len(block):])
    return text[:at.end()] + new + nl + rest


def keep_marks(slug, bosses, portal):
    """Writes the bosses' pins and the way in into the dungeon's definition."""
    dungeon, f = floor_of(slug)
    if not dungeon:
        raise ValueError("this sheet is in no dungeon's definition")
    path = map_editor.def_path(dungeon["slug"])
    with open(path, encoding="utf-8-sig", newline="") as fh:
        text = fh.read()
    data = {"slug": dungeon["slug"], "moved": {name: [f, int(x), int(y)] for name, (x, y) in bosses.items()},
            "floors": [{"start": [list(p) for p in fl.get("start", [])],
                        "areas": {n: [list(p) for p in pts] for n, pts in fl["areas"].items()}} for fl in dungeon["floors"]]}
    text = map_editor.patched(text, data)
    had = "portal" in dungeon["floors"][f - 1]
    if portal is not None or had:
        text = with_portal(text, slug, portal)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return "Saved %d boss mark(s)%s into tools/defs/%s" % (len(bosses), " and the way in" if portal else "", os.path.basename(path))


def kinds_of(img):
    """(floor, rock, water) masks of an underpainting, by its colours: each pixel is of the
    kind whose colour it is nearest. A pixel a brush or the browser blended between two kinds
    (the soft outside of the wall, between rock and the empty page) is so one or the other,
    and never floor, which it was when floor was "whatever is no other kind"."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)

    def far(c, d=None):
        """How far each pixel is from a colour, or from the line between two."""
        c = np.array(c, np.float32)
        if d is None:
            return np.sqrt(((a - c) ** 2).sum(axis=2))
        d = np.array(d, np.float32) - c
        t = np.clip(((a - c) * d).sum(axis=2) / (d * d).sum(), 0, 1)
        return np.sqrt(((a - c - t[..., None] * d) ** 2).sum(axis=2))
    kind = np.argmin([far(levels.LOW, levels.HIGH), far(levels.WALL, levels.LINE), far(levels.WATER), far(GREY)], axis=0)
    return kind == 0, kind == 1, kind == 2


def grown(mask, r):
    """A mask grown by r px all round, evenly (a disc, not the square a MaxFilter grows by,
    which left the wall's outside in steps)."""
    h, w = mask.shape
    out = np.zeros_like(mask)
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        row = np.zeros((h, w + 2 * dx + 1), np.int32)
        row[:, dx + 1:dx + 1 + w] = mask
        run = np.cumsum(row, axis=1)
        wide = run[:, 2 * dx + 1:] > run[:, :w]                       # any of the 2dx+1 px round each
        out[max(0, dy):h + min(0, dy)] |= wide[max(0, -dy):h - max(0, dy)]
    return out


def tidy(img):
    """An underpainting with its rock drawn afresh round the ground painted on it: a band of
    wall round floor and water, rock wherever the ground encloses it, and the thin dark line
    where ground meets rock. Rock painted inside the ground (pillars, edge lines) stays."""
    img = img.convert("RGB")
    floor, rock, water = kinds_of(img)
    ground = floor | water
    band = grown(ground, BAND)
    outside, _ = levels.label(~band)
    rim = np.unique(np.concatenate([outside[0], outside[-1], outside[:, 0], outside[:, -1]]))
    wall = (band | ~np.isin(outside, rim)) & ~ground
    out = np.asarray(img).copy()
    out[~ground] = GREY
    was = np.asarray(img).astype(np.float32)
    dark = rock & (((was - np.array(levels.LINE, np.float32)) ** 2).sum(axis=2)
                   < ((was - np.array(levels.WALL, np.float32)) ** 2).sum(axis=2))
    out[wall] = levels.WALL
    out[wall & (dark | grown(ground, 1))] = levels.LINE              # the lines drawn before (a cliff, an edge) stay
    return Image.fromarray(out)


def check(slug, mend):
    """How far the painting is off its underpainting, and a picture of where (red). With mend,
    the spots are put right in the painting (tools/art/raw) as codex_sheet.conform does."""
    raw = os.path.join(ART, "raw", slug + ".png")
    if not os.path.exists(raw):
        raise ValueError("there is no painting yet")
    if picture(slug, "layout") is None:
        raise ValueError("there is no underpainting to check it against")
    ref = codex_sheet.layout(slug)
    img = Image.open(raw).convert("RGB").resize((W, H), Image.LANCZOS)
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        fixed, off = codex_sheet.conform(img, ref)
    changed = np.abs(np.asarray(fixed).astype(np.int16) - np.asarray(img).astype(np.int16)).max(axis=2) > 6
    mark = np.zeros((H, W, 4), np.uint8)
    mark[changed] = (255, 40, 40, 255)
    if mend:
        onto(raw, fixed).save(raw)
    return {"message": said.getvalue().strip() + ("\nPut right in the painting." if mend else ""),
            "spots": int(changed.sum()), "diff": to_url(Image.fromarray(mark))}


def before_part(slug):
    return os.path.join(ROOT, "refs", "minimap", slug + "-before-part.png")


def start(name, commands):
    """Runs commands one after another in the background; /api/job tells how they are doing."""
    if job["running"]:
        return False, job["running"] + " is still going"
    job.update(running=name, log=[], ok=None)

    def work():
        ok = True
        for cmd in commands:
            run = subprocess.Popen([sys.executable, *cmd], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace")
            for line in run.stdout:
                if line.strip():
                    job["log"].append(line.rstrip())
            if run.wait() != 0:
                ok = False
                break
        job.update(running=None, ok=ok)
    threading.Thread(target=work, daemon=True).start()
    return True, name + " started"


def tool(name):
    return os.path.join(ROOT, "tools", name)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        try:
            if url.path == "/":
                self.send(200, open(PAGE, "rb").read(), "text/html; charset=utf-8")
            elif url.path == "/api/list":
                self.send(200, json.dumps({"slugs": sorted(sheets()), "first": self.server.first}))
            elif url.path == "/api/job":
                self.send(200, json.dumps({"running": job["running"], "ok": job["ok"], "log": job["log"][-14:]}))
            elif q.get("slug", [""])[0] not in sheets():
                self.send(404, "{}")
            elif url.path == "/api/sheet":
                self.send(200, json.dumps(info(q["slug"][0])))
            elif url.path == "/img" and q["layer"][0] in ("layout", "minimap", "heights", "painting", "finished"):
                data = picture(q["slug"][0], q["layer"][0])
                self.send(200, data, "image/png") if data else self.send(404, "{}")
            else:
                self.send(404, "{}")
        except Exception as e:
            self.send(500, json.dumps({"error": str(e)}))

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            slug = body.get("slug")
            if slug not in sheets():
                return self.send(404, "{}")
            more = {}
            if self.path == "/api/keep" and body["layer"] in ("layout", "painting"):
                ok, message = True, keep(slug, body["layer"], body["png"])
            elif self.path == "/api/forget":      # back to the layout drawn from the game's files
                hand = os.path.join(codex_sheet.HAND, slug + ".png")
                if os.path.exists(hand):
                    os.remove(hand)
                ok, message = True, "The underpainting saved by hand is gone"
            elif self.path == "/api/extras":
                more["extras"] = keep_extras(slug, body["extras"])
                ok, message = True, "Saved the sheet's names and notes"
            elif self.path == "/api/marks":
                ok, message = True, keep_marks(slug, {n: tuple(p) for n, p in body["bosses"].items()}, body.get("portal"))
            elif self.path == "/api/tidy":
                more["png"] = to_url(tidy(from_url(body["png"])))
                ok, message = True, "The wall is drawn round the ground"
            elif self.path == "/api/check":
                more = check(slug, bool(body.get("mend")))
                ok, message = True, more.pop("message")
            elif self.path == "/api/repaint" and body.get("box"):
                box = [int(v) for v in body["box"]]
                if len(box) != 4:
                    raise ValueError("a part is four numbers")
                ok, message = start("Repainting the part", [[tool("codex_sheet.py"), "--part", ",".join(map(str, box)), slug],
                                                            [tool("settle_sheet.py"), slug]])
            elif self.path == "/api/unpart":      # the painting as it was before the last part was repainted
                if not os.path.exists(before_part(slug)):
                    raise ValueError("no part has been repainted on this sheet")
                os.replace(before_part(slug), os.path.join(ART, "raw", slug + ".png"))
                ok, message = start("Taking the part back", [[tool("settle_sheet.py"), slug]])
            elif self.path == "/api/repaint":
                ok, message = start("Repainting", [[tool("codex_sheet.py"), slug], [tool("settle_sheet.py"), slug]])
            elif self.path == "/api/finish":
                ok, message = start("Finishing", [[tool("settle_sheet.py"), slug]])
            elif self.path == "/api/build":
                dungeon = floor_of(slug)[0]
                ok, message = map_editor.build(dungeon["slug"]) if dungeon else (False, "This sheet is in no dungeon's definition yet")
            else:
                return self.send(404, "{}")
            self.send(200, json.dumps({"ok": ok, "message": message, **more}))
        except Exception as e:
            self.send(500, json.dumps({"ok": False, "message": str(e)}))


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.first = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    url = "http://127.0.0.1:%d/" % PORT
    print("The Cartographer's Desk is at", url, "(Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

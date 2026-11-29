"""A sheet painter in the browser: put a painted sheet's layout right by hand
over the game's own data, have it repainted, and touch up the painting.

    python tools/sheet_painter.py [slug]          (opens http://127.0.0.1:8766/)

A painted sheet (tools/codex_sheet.py) is made in two steps: a layout, the
underpainting that says what is floor, rock and water, and the painting Codex
makes of it. Both can be worked on here, over layers to trace from:
  minimap        the game's own render of the place from above
  heights        the ground by height (tools/wailing_caverns_levels.py)
  spawn points   where the classic database has creatures standing
  underpainting  the layout: paint floor, rock, water and edge lines on it.
                 Saved to tools/art/layout/<slug>.png, which codex_sheet.py
                 then paints from instead of the one drawn from the game's
                 files (delete the file to go back to that one).
  painting       Codex's painting, as it came (tools/art/raw/<slug>.png):
                 brush, colour picker and clone stamp for small repairs.
  finished       the sheet as the addon will show it (tools/art/<slug>.png)
"Repaint" has Codex paint the saved underpainting anew (some minutes; it
tries up to three times, see codex_sheet.py). "Finish" settles the painting
on the journal's parchment with its marks. "Build and install" rebuilds the
addon's maps and copies the addon into the game.

Where bosses stand and what each area covers is the map editor's
(tools/map_editor.py). Needs refs/ (see make_maps.py), numpy and Pillow.
"""
import base64, http.server, io, json, os, subprocess, sys, threading, urllib.parse, webbrowser

from PIL import Image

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
# sheets painted from a layout of their own ground, and the minimap each is a part of
SHEETS = {slug: "wailing-caverns" for slug, (_, style) in codex_sheet.ABOUT.items() if not isinstance(style, str)}
job = {"running": None, "log": [], "ok": None}


def floor_of(slug):
    """(the dungeon's definition, the floor drawn on this sheet) or (None, None)."""
    for dungeon in make_maps.definitions():
        for floor in dungeon["floors"]:
            if floor.get("art") == slug:
                return dungeon, floor
    return None, None


def spawns(slug):
    """[[name, x, y, height]]: the classic database's spawn points on the sheet."""
    dungeon, floor = floor_of(slug)
    path = os.path.join(ROOT, "refs", "classicdb", "creatures.json")
    if not floor or "frame" not in floor or not os.path.exists(path):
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
    dungeon, floor = floor_of(slug)
    marks = []
    if dungeon:
        f = dungeon["floors"].index(floor) + 1
        marks = [[name, x, y] for name, (g, x, y) in dungeon.get("bosses", {}).items() if g == f]
        marks += [["(the way in)", *floor["portal"]]] if "portal" in floor else []
    return {
        "slug": slug, "width": W, "height": H, "spawns": spawns(slug), "marks": marks,
        "hand": os.path.exists(os.path.join(codex_sheet.HAND, slug + ".png")),
        "kinds": {"floor, high": levels.HIGH, "floor, low": levels.LOW, "rock": levels.WALL, "edge line": levels.LINE,
                  "water": levels.WATER, "nothing": (110, 110, 110)},
    }


def picture(slug, layer):
    """A layer as PNG bytes, or None where there is none."""
    if layer == "layout":
        img = Image.open(codex_sheet.layout(slug))
    elif layer == "minimap":
        img = codex_sheet.cropped(SHEETS[slug], slug)
    elif layer == "heights":
        if not os.path.exists(os.path.join(ROOT, "refs", "minimap", slug + "-heights.png")):
            return None
        img = codex_sheet.cropped(slug + "-heights", slug)
    else:
        path = os.path.join(ART, "raw", slug + ".png") if layer == "painting" else os.path.join(ART, slug + ".png")
        if not os.path.exists(path):
            return None
        img = Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def keep(slug, layer, data_url):
    img = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
    if img.size != (W, H):
        raise ValueError("the picture is %dx%d, not %dx%d" % (*img.size, W, H))
    if layer == "layout":
        os.makedirs(codex_sheet.HAND, exist_ok=True)
        path = os.path.join(codex_sheet.HAND, slug + ".png")
    else:
        path = os.path.join(ART, "raw", slug + ".png")
    img.save(path)
    return "Saved " + os.path.relpath(path, ROOT)


def start(name, slug, commands):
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
                self.send(200, json.dumps({"slugs": sorted(SHEETS), "first": self.server.first}))
            elif url.path == "/api/job":
                self.send(200, json.dumps({"running": job["running"], "ok": job["ok"], "log": job["log"][-12:]}))
            elif q.get("slug", [""])[0] not in SHEETS:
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
            if slug not in SHEETS:
                return self.send(404, "{}")
            if self.path == "/api/keep" and body["layer"] in ("layout", "painting"):
                ok, message = True, keep(slug, body["layer"], body["png"])
            elif self.path == "/api/forget":      # back to the layout drawn from the game's files
                hand = os.path.join(codex_sheet.HAND, slug + ".png")
                if os.path.exists(hand):
                    os.remove(hand)
                ok, message = True, "The underpainting is the one drawn from the game's files again"
            elif self.path == "/api/repaint":
                ok, message = start("Repainting", slug, [[tool("codex_sheet.py"), slug], [tool("settle_sheet.py"), slug]])
            elif self.path == "/api/finish":
                ok, message = start("Finishing", slug, [[tool("settle_sheet.py"), slug]])
            elif self.path == "/api/build":
                ok, message = map_editor.build(floor_of(slug)[0]["slug"])
            else:
                return self.send(404, "{}")
            self.send(200, json.dumps({"ok": ok, "message": message}))
        except Exception as e:
            self.send(500, json.dumps({"ok": False, "message": str(e)}))


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.first = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    url = "http://127.0.0.1:%d/" % PORT
    print("Sheet painter at", url, "(Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

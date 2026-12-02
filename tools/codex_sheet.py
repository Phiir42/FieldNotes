"""Has Codex paint a map sheet in the style of the game's own dungeon maps,
for a dungeon the game has no sheet for.

    python tools/codex_sheet.py [--dry] [slug ...]      (default: every dungeon below)
    python tools/codex_sheet.py --part x0,y0,x1,y1 slug (paints only that part of the sheet anew)

For each dungeon it gives Codex the dungeon's minimap (cropped as in
tools/draw_minimap_sheet.py) for the layout and one of the game's sheets for
the style, and saves the painting to tools/art/<slug>.png, replacing the
sheet draw_minimap_sheet.py made. Afterwards check the areas still sit on the
right rooms (python tools/make_maps.py --only <slug>, then look at
refs/preview/<slug>-1-cells.png) and run python tools/make_maps.py.
--dry only writes the layout references (refs/minimap/<slug>-layout.png).

Wailing Caverns' two sheets are painted from a diagram of the cave's ground
instead (tools/wailing_caverns_levels.py), with several of the game's cave
sheets for the style and a prompt of their own (GROUND); the painting is
then slid back onto its layout (register).

--part has Codex paint one rectangle of a sheet again (sheet pixels, as the
sheet painter shows them) and sets it into the painting kept in
tools/art/raw/, leaving the rest of the painting as it is; run
tools/settle_sheet.py afterwards. The painting as it was is kept as
refs/minimap/<slug>-before-part.png.

A painting is kept as large as Codex makes it (1536x1024, make_maps.BIG) and
shipped so; it is judged and mended at the sheet's reference size (1002x668),
and what that changes is laid over the large painting (make_maps.carried).
"""
import glob, json, os, subprocess, sys, time

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draw_minimap_sheet import SHEETS, ROOT, W, H
from make_maps import BIG, carried
import wailing_caverns_levels as levels

CROPS = dict({k: v["crop"] for k, v in SHEETS.items()}, **{
    "alcaz-prison": (120, 170, 450, 390),
    # the two levels of the whole cave's minimap (wailing-caverns), each in the middle of its page
    "wailing-caverns-lower": (-388, -82, 1588, 1235),
    "wailing-caverns-upper": (360, -82, 2336, 1235),
    # the flooded hall's own minimap, on its page (tools/fetch_wmo_minimap.py --model)
    "the-drowned-city-hall": (0, 0, 892, 595),
})
CAVES = ["wailing-caverns-1", "ragefire-chasm-1", "razorfen-kraul-1", "blackfathom-deeps-1"]
# (what it is, which of the game's sheets to imitate: one, or several for a layout drawn from the ground)
ABOUT = {
    "alcaz-prison": ("a stone prison of corridors, cell blocks and round chambers", "scarlet-monastery-2"),
    "the-hall-of-thanes": ("a dwarven hall of stone chambers below, opening onto snowy mountain ledges above", "scarlet-monastery-2"),
    "the-drowned-city": ("a ruined troll temple city on the sea bed: stone courts around an octagonal pool, with rocky paths", "zul-farrak-1"),
    "the-drowned-city-hall": ("a flooded troll temple hall under the sea bed, all indoors: a long plank-floored corridor "
                              "coming in from the north, a small sandy side room, a sandy antechamber, a round chamber "
                              "full of water with a ring walkway in the east, and a large flooded hall with three "
                              "long raised plank walkways, with a short corridor leaving its south-west corner", "zul-farrak-1"),
    "blackmaw-hold": ("a furbolg hold: forest clearings and rocky dens under a snowy ridge", "zul-farrak-1"),
    "ruins-of-lordaeron": ("the ruined walled capital of Lordaeron: streets and courtyards around a domed palace", "zul-farrak-1"),
    "kroldok-stronghold": ("an ogre stronghold of stone towers and walls winding up a hillside", "zul-farrak-1"),
    "the-shapers-terrace": ("a titan garden: plains, tar pits, crystal springs and rocky highlands", "zul-farrak-1"),
    "wailing-caverns-lower": ("the lower level of a winding natural cave system with no buildings: a spiral pit in the west, "
                              "a long river gully through the middle, a pool with an island in the north, a long cavern "
                              "floor with a stream in the south-east, and a short passage running south from the gully", CAVES),
    "wailing-caverns-upper": ("the upper level of a winding natural cave system with no buildings: a maze of twisting "
                              "tunnels with a few small pools, and in the west a tall cavern with a stream along its floor, "
                              "narrow ledges climbing its western wall and a high flat plateau at its northern end", CAVES),
    "excavation-site-wetlands": ("a marshy valley between rocky hills: a pond with wooden docks, a winding stream valley, and a dig site with bones and a square excavation", "zul-farrak-1"),
}
PROMPT = """Generate one image with your image generation tool. Do not write code.

Image 1 is a top-down minimap of a World of Warcraft dungeon: {what}. Image 2 is one of the game's official dungeon map sheets, shown only for its art style.

Paint a new dungeon map sheet of the place in image 1, in exactly the style of image 2: an aged tan parchment page filling the whole image, with the dungeon painted on it top-down in the game's hand-painted map style (pale floors and paths, dark outlined walls and cliffs, soft shadows, muted earthy colours), fading into bare parchment around the edges.

Requirements:
- Landscape 3:2 image (1536x1024).
- Keep the layout of image 1: the same rooms, buildings, paths and landmarks, in the same positions and proportions. Do not add, remove, mirror or rearrange anything. Leave out the surroundings that are not part of the dungeon.
- The dungeon sits in the same place on the page as in image 1, with plain parchment everywhere else.
- No text, no labels, no numbers, no legend, no compass, no title banner, no icons.
"""

# for a layout drawn from the dungeon's own ground (tools/wailing_caverns_levels.py): an underpainting
# already in the game's colours and shapes, so that the painter adds the hand and the paper and nothing else
GROUND = """Generate one image with your image generation tool. Do not write code.

Image 1 is a flat-colour underpainting of a World of Warcraft dungeon map, seen from straight above: {what}. Its shapes are exact and final. Its colours mean:
- pale tan: floor you can walk on (a darker tan is lower floor);
- dark brown: solid rock or wall. The band of dark brown around the floor is the wall of the place; every patch of dark brown standing inside the floor is a pillar or rock of that same wall;
- thin near-black lines: the edge where floor meets rock, or where floor drops to lower floor;
- pale grey-blue: water;
- flat grey: nothing. It becomes the bare parchment of the page.
The other images are official dungeon map sheets from the game. They are drawn in exactly these conventions: look at how their walls are one soft dark brown band, how their pillars are flat blobs of that same brown, and how flat and pale their floors are.

Repaint image 1 as a finished sheet in the style of those official sheets. Your work is the surface only: aged parchment grain over everything, soft hand-painted mottling inside each colour area, slightly soft and irregular hand-drawn edges, and the outer edge of the wall band fading softly into the parchment page.

Requirements:
- Landscape 3:2 image (1536x1024). An aged tan parchment page fills the whole image.
- Every shape of image 1 stays exactly where it is, at its size: every floor, every dark brown patch, every line, every pool. Do not add, remove, merge, move, mirror or resize anything.
- Each area keeps its colour family: floor stays pale tan, rock stays dark brown, water stays pale grey-blue. Never paint water where image 1 has none. Never paint floor over a dark brown patch, however small.
- Rock is flat: no boulders, no highlights, no cast shadows, no 3D shading. Pillars are simply patches of the wall's brown with a thin dark outline, as on the official sheets.
- Floors are flat and clean: no scattered stones, dots, cracks or patches that are not in image 1.
- No text, no labels, no numbers, no legend, no compass, no title banner, no icons, no creatures, no page border ornaments.
"""


# for one part of a sheet painted again (part): the part is given enlarged, with the painting round it
PART = """Generate one image with your image generation tool. Do not write code.

Image 1 is an enlarged part of a flat-colour underpainting I drew myself for a new, original map sheet of a World of Warcraft dungeon, seen from straight above. The whole place is {what}; this is only a part cut from the middle of my sheet. Its shapes are exact and final. Its colours mean:
- pale tan: floor you can walk on (a darker tan is lower floor);
- dark brown: solid rock or wall. The band of dark brown around the floor is the wall of the place; every patch of dark brown standing inside the floor is a pillar or rock of that same wall;
- thin near-black lines: the edge where floor meets rock, or where floor drops to lower floor;
- pale grey-blue: water;
- flat grey: nothing. It is the bare parchment of the page.
Image 2 is the same part of my own sheet as I have it painted now, enlarged the same. It is given only for its colours, its parchment and the size of its brushwork and grain: its shapes may be wrong, so take every shape from image 1.
The other images are official dungeon map sheets from the game, shown only for their art style and never to be copied; they are drawn in these conventions: their walls are one soft dark brown band, their pillars flat blobs of that same brown, their floors flat and pale.

Repaint image 1 as this part of the finished sheet, so that it can be set back into the painting image 2 was cut from without showing: the same parchment colour, the same floor, rock and water colours, the same coarse soft grain as image 2. Your work is the surface only: parchment grain over everything, soft hand-painted mottling inside each colour area, slightly soft and irregular hand-drawn edges, and the outer edge of the wall band fading softly into the parchment.

Requirements:
- Landscape 3:2 image (1536x1024).
- This is a part cut from a larger painting: paint right up to all four edges. No page border, no frame, no vignette, no darkened or burnt edges, no fading out towards the edges of the image. Shapes that run off the edge of image 1 run off the edge of your painting.
- Every shape of image 1 stays exactly where it is, at its size: every floor, every dark brown patch, every line, every pool. Do not add, remove, merge, move, mirror or resize anything.
- Each area keeps its colour family: floor stays pale tan, rock stays dark brown, water stays pale grey-blue, flat grey becomes bare parchment. Never paint water where image 1 has none. Never paint floor over a dark brown patch, however small.
- Rock is flat: no boulders, no highlights, no cast shadows, no 3D shading. Pillars are simply patches of the wall's brown with a thin dark outline.
- A small rock or pillar keeps the very outline and size it has in image 1: do not round it into a dot and do not make it larger. A thin line or ragged strip of rock stays one continuous stroke of the width it has in image 1: never break it into a row of round beads, and never end it in a blob.
- Floors are flat and clean: no scattered stones, dots, cracks or patches that are not in image 1.
- No text, no labels, no numbers, no legend, no compass, no title banner, no icons, no creatures.
"""


def classes(ref):
    """The layout reference by kind: (floor, rock, water) masks at the sheet's size."""
    lay = np.asarray(Image.open(ref).convert("RGB")).astype(np.float32)

    def near(colour, by):
        return np.sqrt(((lay - np.array(colour, np.float32)) ** 2).sum(axis=2)) < by
    inside = np.abs(lay - 110).max(axis=2) > 12
    rock = inside & (near(levels.WALL, 45) | near(levels.LINE, 45))
    water = inside & ~rock & near(levels.WATER, 28)
    return inside & ~rock & ~water, rock, water


LIKE = 0.9   # a painting less like its layout than this is of something else (a right one is 0.99 or more)


def like(img, floor, rock):
    """How well a painting tells floor from rock where its layout has them: the share of the
    pixels well inside either that lie on the right side of the lightness dividing the two,
    floor and rock counted alike. 0.5 is no better than chance: now and then the painter
    hands back a picture of something else altogether, which the mending below would take
    for a painting a little off."""
    lum = np.asarray(img, np.float32)[..., :3].mean(axis=2)

    def sure(k):
        return np.asarray(Image.fromarray((k * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))) > 0
    f, r = lum[sure(floor)], lum[sure(rock)]
    if len(f) < 200 or len(r) < 200:
        return 1.0
    if np.median(f) <= np.median(r):
        return 0.0
    cut = (np.median(f) + np.median(r)) / 2
    return float(((f > cut).mean() + (r < cut).mean()) / 2)


def conform(img, ref):
    """(the painting put right, how much of it was wrong): where the painter gave a spot
    another kind than the layout has there (floor over a pillar, a pool that is not one),
    the spot is repainted in the painting's own colour for the right kind, keeping its grain."""
    kinds = classes(ref)
    a = np.asarray(img).astype(np.float32)
    soft = np.asarray(img.filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32)
    sure = [np.asarray(Image.fromarray((k * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))) > 0 for k in kinds]
    tone = [np.median(soft[k], axis=0) if k.sum() > 50 else None for k in sure]
    dist = np.stack([np.sqrt(((soft - t) ** 2).sum(axis=2)) if t is not None else np.full(a.shape[:2], 1e9) for t in tone])
    seen = dist.argmin(axis=0)
    wrong = np.zeros(a.shape[:2], bool)
    out = a.copy()
    grain = a - np.asarray(img.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    share = []
    for i, k in enumerate(sure):
        bad = k & (seen != i) & (dist[i] > 30)
        share.append(bad.sum() / max(1, k.sum()))
        wrong |= bad
        if tone[i] is not None:
            out[bad] = tone[i] + grain[bad]
    m = np.asarray(Image.fromarray((wrong * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
                   .filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)[..., None] / 255
    fixed = Image.fromarray(np.clip(a * (1 - m) + out * m, 0, 255).astype(np.uint8))
    # A painter that only pasted the underpainting on a page leaves the wall's outer edge as
    # hard as the underpainting's; a painted one is soft there.
    lay = np.asarray(Image.open(ref).convert("RGB")).astype(np.int16)
    outside = Image.fromarray(((np.abs(lay - 110).max(axis=2) <= 12) * 255).astype(np.uint8))
    ring = (np.asarray(outside) > 0) & (np.asarray(outside.filter(ImageFilter.MinFilter(7))) == 0)
    gy, gx = np.gradient(np.asarray(img.convert("L")).astype(np.float32))
    hard = float(np.percentile(np.hypot(gx, gy)[ring], 90)) if ring.any() else 0.0
    print("  off the layout: floor %.1f%%, rock %.1f%%, water %.1f%%; outer edge %.0f (hard above %d)"
          % (*(100 * v for v in share), hard, HARD))
    return fixed, max(share) + (1 if hard > HARD else 0)


HAND = os.path.join(ROOT, "tools", "art", "layout")   # layouts put right by hand (tools/sheet_painter.py)


def cropped(name, slug):
    """A picture on the minimap's canvas (refs/minimap/<name>.png), cut and sized as the slug's sheet."""
    src = Image.open(os.path.join(ROOT, "refs", "minimap", name + ".png")).convert("RGBA")
    left, top, right, bottom = CROPS[slug]
    flat = Image.new("RGBA", (right - left, bottom - top), (110, 110, 110, 255))  # (a crop may overhang the minimap)
    flat.alpha_composite(src.crop((max(left, 0), max(top, 0), min(right, src.width), min(bottom, src.height))),
                         (max(-left, 0), max(-top, 0)))
    return flat.resize((W, H), Image.LANCZOS).convert("RGB")


def layout(slug):
    """Writes the layout reference a sheet is painted from and returns its path: the one put
    right by hand (tools/art/layout/<slug>.png) if there is one, else the one drawn from the
    game's files."""
    path = os.path.join(ROOT, "refs", "minimap", slug + "-layout.png")
    hand = os.path.join(HAND, slug + ".png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    (Image.open(hand).convert("RGB") if os.path.exists(hand) else cropped(slug, slug)).save(path)
    return path


def by_hand(slug):
    return os.path.exists(os.path.join(HAND, slug + ".png"))


def extras(slug):
    """What the sheet painter keeps beside a sheet (tools/art/layout/<slug>.json): "labels"
    [{"text", "x", "y", "size"}] written on the finished sheet, and "what" and "styles",
    which say what the place is and which of the game's sheets to paint it like."""
    path = os.path.join(HAND, slug + ".json")
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def about(slug):
    """(what the place is, the style sheets, whether it is painted from an underpainting).
    A sheet with a layout made by hand is painted from it as an underpainting, whatever it was
    painted from before."""
    what, style = ABOUT.get(slug, ("a dungeon", CAVES))
    more = extras(slug)
    ground = not isinstance(style, str) or by_hand(slug)
    styles = more.get("styles") or ([style] if isinstance(style, str) else style)
    return more.get("what") or what, styles, ground


def moved(img, dx, dy):
    w, h = img.size
    ys, xs = np.clip(np.arange(h) - dy, 0, h - 1), np.clip(np.arange(w) - dx, 0, w - 1)
    return Image.fromarray(np.asarray(img)[ys][:, xs])


def register(img, ref):
    return moved(img, *offset(img, ref))


def offset(img, ref):
    """How far (dx, dy) the painting must be moved to lie on its layout reference: the
    painter keeps the shape and size of a cave but lets it wander on the page, and its marks
    are placed by the layout."""
    lay = np.asarray(Image.open(ref).convert("RGB")).astype(np.int16)
    want = (np.abs(lay - 110).max(axis=2) > 12).astype(np.float32)
    a = np.asarray(img).astype(np.float32)
    e = int(H * 0.06)
    paper = np.median(np.concatenate([a[:e].reshape(-1, 3), a[-e:].reshape(-1, 3)]), axis=0)
    got = (np.sqrt(((a - paper) ** 2).sum(axis=2)) > 40).astype(np.float32)
    corr = np.fft.irfft2(np.fft.rfft2(want) * np.conj(np.fft.rfft2(got)), want.shape)
    dy, dx = np.unravel_index(corr.argmax(), corr.shape)
    dy, dx = (dy + H // 2) % H - H // 2, (dx + W // 2) % W - W // 2
    print("  moved by (%d, %d)" % (dx, dy))
    return int(dx), int(dy)


HARD = 22
TRIES, GOOD = 3, 0.04   # a painting from the ground is done again while this share of some kind is off the layout


def ask(prompt, pictures):
    """What Codex paints when told the prompt and shown the pictures (paths), as large as it
    paints (BIG), or None."""
    started = time.time()
    subprocess.run(["codex", "exec", "--sandbox", "workspace-write", *[a for p in pictures for a in ("-i", p)], "-"],
                   input=prompt, text=True, cwd=ROOT, shell=(os.name == "nt"), check=True, stdout=subprocess.DEVNULL)
    made = [p for p in glob.glob(os.path.join(os.path.expanduser("~"), ".codex", "generated_images", "**", "*.png"),
                                 recursive=True) if os.path.getmtime(p) > started]
    for stray in glob.glob(os.path.join(ROOT, "*.png")):      # (the painter leaves a copy in the project)
        if os.path.getmtime(stray) > started:
            os.remove(stray)
    if not made:
        print("!! Codex made no image")
        return None
    return Image.open(max(made, key=os.path.getmtime)).convert("RGB").resize(BIG, Image.LANCZOS)


def small(img):
    return img if img.size == (W, H) else img.resize((W, H), Image.LANCZOS)


def paint(slug):
    what, styles, ground = about(slug)
    ref = layout(slug)
    images = [os.path.join(ROOT, "refs", s + ".png") for s in styles]
    best = None
    for _ in range(TRIES if ground else 1):
        img = ask((GROUND if ground else PROMPT).format(what=what), [ref, *images])
        if img is None:
            continue
        if not ground:
            best = (0, img)
            break
        dx, dy = offset(small(img), ref)
        img = moved(img, round(dx * BIG[0] / W), round(dy * BIG[1] / H))
        floor, rock, _ = classes(ref)
        if like(small(img), floor, rock) < LIKE:
            print("!! Codex painted something else (%.2f like the layout); not used" % like(small(img), floor, rock))
            continue
        fixed, off = conform(small(img), ref)
        img = carried(img, fixed)
        if best is None or off < best[0]:
            best = (off, img)
        if off <= GOOD:
            break
    if best is None:
        return
    out = os.path.join(ROOT, "tools", "art", slug + ".png")
    best[1].save(out)
    raw = os.path.join(ROOT, "tools", "art", "raw", slug + ".png")   # (settle_sheet.py works from this one)
    os.makedirs(os.path.dirname(raw), exist_ok=True)
    best[1].save(raw)
    print("wrote", out)


ZOOM = 2        # a part is painted at most this many times larger than it is on the sheet
SMALL = 24      # px: the least a part may measure
FEATHER = 8     # px inside the part's edge over which the new painting takes over from the old
SLIP = 10       # px a part's painting may be slid to lie on its layout


def frame_of(box):
    """The 3:2 piece of the sheet shown to the painter for a part: the part with room round
    it, no smaller than the sheet over ZOOM, kept on the sheet."""
    x0, y0, x1, y1 = box
    w = min(W, max((x1 - x0) * 1.3, (y1 - y0) * 1.3 * W / H, W / ZOOM))
    w, h = int(round(w)), int(round(w * H / W))
    left = int(round(min(max((x0 + x1) / 2 - w / 2, 0), W - w)))
    top = int(round(min(max((y0 + y1) / 2 - h / 2, 0), H - h)))
    return left, top, left + w, top + h


def slid(patch, lay):
    """The part's painting moved by a few px to lie on its layout (both arrays, the same size)."""
    def grey(a):
        g = a.astype(np.float32).mean(axis=2)
        return g - g.mean()
    want, got = grey(lay), grey(patch)
    corr = np.fft.irfft2(np.fft.rfft2(want) * np.conj(np.fft.rfft2(got)), want.shape)
    h, w = want.shape
    dy, dx = np.unravel_index(corr.argmax(), corr.shape)
    dy, dx = (dy + h // 2) % h - h // 2, (dx + w // 2) % w - w // 2
    if max(abs(dx), abs(dy)) > SLIP:
        dx = dy = 0
    print("  moved by (%d, %d)" % (dx, dy))
    ys, xs = np.clip(np.arange(h) - dy, 0, h - 1), np.clip(np.arange(w) - dx, 0, w - 1)
    return patch[ys][:, xs], int(dx), int(dy)


def toned(patch, old, kinds):
    """The part's painting with each kind's colour brought to what the painting round it has
    for that kind, and its grain made as strong (a part painted larger and brought down to
    size comes out smoother than the sheet). Float arrays; kinds: masks of the same size."""
    def fine(a):
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        return a - np.asarray(img.filter(ImageFilter.GaussianBlur(2))).astype(np.float32)
    grain, was = fine(patch), fine(old)
    shift = np.zeros_like(patch)
    total = np.zeros(patch.shape[:2], np.float32)
    more = np.zeros(patch.shape[:2], np.float32)
    for k in kinds:
        sure = np.asarray(Image.fromarray((k * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))) > 0
        if sure.sum() < 50:
            continue
        by = np.median(old[sure], axis=0) - np.median(patch[sure], axis=0)
        wide = np.asarray(Image.fromarray((k * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32) / 255
        shift += wide[..., None] * by
        total += wide
        gain = float(np.clip(was[sure].std() / max(grain[sure].std(), 0.1), 1, 3))     # (away from the edges only)
        more += (gain - 1) * np.asarray(Image.fromarray((sure * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
    return patch + shift / np.maximum(total, 1e-3)[..., None] + grain * more[..., None]


def part(slug, box):
    """Has the painter paint one rectangle of the sheet again (box: x0, y0, x1, y1 in sheet px)
    and sets it into the painting in tools/art/raw; nothing outside the rectangle changes."""
    x0, y0, x1, y1 = box = [int(v) for v in box]
    if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H and x1 - x0 >= SMALL and y1 - y0 >= SMALL):
        raise ValueError("the part must lie on the sheet and measure %d px or more each way" % SMALL)
    raw = os.path.join(ROOT, "tools", "art", "raw", slug + ".png")
    if not os.path.exists(raw):
        raise ValueError("there is no painting to set a part into")
    what, styles, _ = about(slug)
    ref = layout(slug)
    lay = Image.open(ref).convert("RGB")
    large = Image.open(raw).convert("RGB")
    was = small(large)
    old = np.asarray(was).astype(np.float32)
    frame = left, top, right, bottom = frame_of(box)
    size = (right - left, bottom - top)
    shown = [os.path.join(ROOT, "refs", "minimap", slug + "-part-%s.png" % n) for n in ("layout", "now")]
    lay.crop(frame).resize((W, H), Image.NEAREST).save(shown[0])
    was.crop(frame).resize((W, H), Image.LANCZOS).save(shown[1])
    inner = Image.new("L", (W, H), 0)
    inner.paste(255, (x0 + FEATHER, y0 + FEATHER, x1 - FEATHER, y1 - FEATHER))
    m = np.asarray(inner.filter(ImageFilter.GaussianBlur(FEATHER / 3))).astype(np.float32)[..., None] / 255
    m[:y0], m[y1:], m[:, :x0], m[:, x1:] = 0, 0, 0, 0
    floor, rock, water = (k[top:bottom, left:right] for k in classes(ref))
    kinds = (floor, rock, water, ~(floor | rock | water))
    best = None
    for _ in range(TRIES):
        img = ask(PART.format(what=what), shown + [os.path.join(ROOT, "refs", s + ".png") for s in styles[:3]])   # (the painter takes five pictures at most)
        if img is None:
            continue
        patch, dx, dy = slid(np.asarray(img.resize(size, Image.LANCZOS)), np.asarray(lay.crop(frame)))
        if like(patch, floor, rock) < LIKE:
            print("!! Codex painted something else (%.2f like the layout); not used" % like(patch, floor, rock))
            continue
        patch = toned(patch.astype(np.float32), old[top:bottom, left:right], kinds)
        whole = old.copy()
        whole[top:bottom, left:right] = patch
        whole = Image.fromarray(np.clip(old * (1 - m) + whole * m, 0, 255).astype(np.uint8))
        fixed, _ = conform(whole, ref)      # (judged and mended on the whole sheet, kept only in the part)
        wrong = (np.abs(np.asarray(fixed).astype(np.int16) - np.asarray(whole).astype(np.int16)).max(axis=2) > 6)[y0:y1, x0:x1]
        off = float(wrong.mean())
        print("  in the part: %.1f%% off its layout" % (100 * off))
        out = np.where(m > 0, old * (1 - m) + np.asarray(fixed).astype(np.float32) * m, old)
        if best is None or off < best[0]:
            best = (off, Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), img, dx, dy)
        if off <= GOOD:
            break
    if best is None:
        return False
    large.save(os.path.join(ROOT, "refs", "minimap", slug + "-before-part.png"))
    done = best[1]
    if large.size != (W, H):        # the part goes into a large painting as large as it was painted
        k = large.width / W
        edges = [round(v * k) for v in frame]
        fine = moved(best[2].resize((edges[2] - edges[0], edges[3] - edges[1]), Image.LANCZOS), round(best[3] * k), round(best[4] * k))
        mm = np.clip(np.asarray(Image.fromarray(m[..., 0]).resize(large.size, Image.BILINEAR)), 0, 1)[..., None]
        a = np.asarray(large).astype(np.float32)
        new = a.copy()
        new[edges[1]:edges[3], edges[0]:edges[2]] = np.asarray(fine)
        new = Image.fromarray(np.clip(a * (1 - mm) + new * mm, 0, 255).astype(np.uint8))
        done = Image.fromarray(np.where(mm > 0, np.asarray(carried(new, done)), np.asarray(large)))
    done.save(raw)
    print("painted the part (%d, %d)-(%d, %d) into" % (x0, y0, x1, y1), raw)
    return True


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"]
    if args[:1] == ["--part"]:
        sys.exit(0 if part(args[2], args[1].split(",")) else 1)
    for slug in args or ABOUT:
        print(layout(slug)) if "--dry" in sys.argv else paint(slug)

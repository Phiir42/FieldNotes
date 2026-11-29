"""Has Codex paint a map sheet in the style of the game's own dungeon maps,
for a dungeon the game has no sheet for.

    python tools/codex_sheet.py [--dry] [slug ...]      (default: every dungeon below)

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
"""
import glob, os, subprocess, sys, time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draw_minimap_sheet import SHEETS, ROOT, W, H

CROPS = dict({k: v["crop"] for k, v in SHEETS.items()}, **{
    "alcaz-prison": (120, 170, 450, 390),
    # the two levels of the whole cave's minimap (wailing-caverns), each in the middle of its page
    "wailing-caverns-lower": (-388, -82, 1588, 1235),
    "wailing-caverns-upper": (360, -82, 2336, 1235),
})
CAVES = ["wailing-caverns-1", "ragefire-chasm-1", "razorfen-kraul-1", "blackfathom-deeps-1"]
# (what it is, which of the game's sheets to imitate: one, or several for a layout drawn from the ground)
ABOUT = {
    "alcaz-prison": ("a stone prison of corridors, cell blocks and round chambers", "scarlet-monastery-2"),
    "the-hall-of-thanes": ("a dwarven hall of stone chambers below, opening onto snowy mountain ledges above", "scarlet-monastery-2"),
    "the-drowned-city": ("a ruined troll temple city on the sea bed: stone courts around an octagonal pool, with rocky paths", "zul-farrak-1"),
    "blackmaw-hold": ("a furbolg hold: forest clearings and rocky dens under a snowy ridge", "zul-farrak-1"),
    "ruins-of-lordaeron": ("the ruined walled capital of Lordaeron: streets and courtyards around a domed palace", "zul-farrak-1"),
    "kroldok-stronghold": ("an ogre stronghold of stone towers and walls winding up a hillside", "zul-farrak-1"),
    "the-shapers-terrace": ("a titan garden: plains, tar pits, crystal springs and rocky highlands", "zul-farrak-1"),
    "wailing-caverns-lower": ("the lower level of a winding natural cave system with no buildings: a spiral pit in the west, "
                              "a long river gully through the middle, a pool with an island in the north, a long cavern "
                              "floor with a stream in the south-east, and a short passage running south from the gully. "
                              "That passage is the way in: its southern tip is open, and there the floor fades softly "
                              "into bare parchment with no wall drawn across it", CAVES),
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

# for a layout drawn from the dungeon's own ground (tools/wailing_caverns_levels.py): several style sheets
GROUND = """Generate one image with your image generation tool. Do not write code.

Image 1 is a plain survey diagram, seen from straight above, of the walkable ground of a World of Warcraft dungeon: {what}. It is not art. In it:
- sand colour is ground you can walk on; paler sand is higher ground, darker sand is lower, and a sudden change of shade is a ledge or a drop;
- blue is water;
- a dark brown patch is rock standing on the ground: the foot of a cave wall, a pillar, a boulder or a rockfall, where nobody can walk;
- a thin dark brown line across or along the sand is the edge of a drop: the ground on one side is yards higher than on the other and nobody can walk across the line. Where a strip of paler ground runs between two such lines across darker ground, it is a natural rock bridge passing over a lower passage;
- flat grey is not cave: around the cave it is the solid rock outside, and a grey hole inside the ground is a pillar of that same rock, joining floor to ceiling.
The other images are official dungeon map sheets from the game, shown only for their art style. Study how they draw cave floors, cave walls, rock outcrops, ledges and water.

Paint a new dungeon map sheet of the place in image 1, in exactly the style of those sheets: an aged tan parchment page filling the whole image, with the cave painted on it top-down in the game's hand-painted map style (pale earthen floors, a dark irregular rim of rock wall around every chamber and tunnel, soft shadows, muted earthy colours), fading into bare parchment around the edges.

Requirements:
- Landscape 3:2 image (1536x1024).
- Keep the layout of image 1 exactly: the same chambers, tunnels, openings and water, in the same positions, sizes and proportions. Do not add, remove, mirror, straighten or rearrange anything. Every passage that is open in image 1 stays open and every gap between passages stays closed.
- Image 1 gives positions only. Do not copy its flat colours, its facets, its jagged triangle edges or any stray speck or line: draw smooth natural cave outlines through them, as in the style sheets.
- Make what can be walked on unmistakable. Floors are pale and clean. Two kinds of thing stand in the floor, and they must look different. A grey hole inside the floor is a pillar: paint it as a hole in the map, exactly like the outside of the cave - the same flat parchment tone as the page around the cave, ringed by the same dark rim of wall as the cave's outer edge, with no boulder, no shading and no highlight on top. A dark brown patch is a loose rock or boulder lying on the floor: paint it as a small solid mass of dark, heavily outlined rock with a cast shadow. Keep each where it is and at its size. Do not add rocks, rubble, dots or dark patches anywhere else on the floors, and do not turn a pillar into a boulder or a boulder into a pillar.
- Every thin dark line in image 1 is kept, exactly where it is, as a firm dark cliff edge with a shadow cast onto the lower (darker) side, so that it is plain the two sides are at different heights and do not join. Never smooth a line away or merge the ground on its two sides into one open floor. A bridge is drawn passing over the lower passage, which disappears beneath it. Higher ground stays a little paler than lower ground.
- Water is a muted blue-green with a darker shoreline, and only where image 1 is blue: the same pools, of the same shape and size. Never paint water anywhere else, least of all in a grey hole or on a dark brown patch.
- The cave sits in exactly the same place on the page as in image 1 and at the same size: do not centre it or move it up or down, with plain parchment everywhere else. The flat grey around it is not rock to be painted: it becomes parchment.
- No text, no labels, no numbers, no legend, no compass, no title banner, no icons, no creatures.
"""


def layout(slug):
    src = Image.open(os.path.join(ROOT, "refs", "minimap", slug + ".png")).convert("RGBA")
    left, top, right, bottom = CROPS[slug]
    flat = Image.new("RGBA", (right - left, bottom - top), (110, 110, 110, 255))  # (a crop may overhang the minimap)
    flat.alpha_composite(src.crop((max(left, 0), max(top, 0), min(right, src.width), min(bottom, src.height))),
                         (max(-left, 0), max(-top, 0)))
    path = os.path.join(ROOT, "refs", "minimap", slug + "-layout.png")
    flat.resize((W, H), Image.LANCZOS).convert("RGB").save(path)
    return path


def register(img, ref):
    """The painting moved to lie on its layout reference: the painter keeps the shape and
    size of a cave but lets it wander on the page, and its marks are placed by the layout."""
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
    ys, xs = np.clip(np.arange(H) - dy, 0, H - 1), np.clip(np.arange(W) - dx, 0, W - 1)
    return Image.fromarray(np.asarray(img)[ys][:, xs])


def paint(slug):
    what, style = ABOUT[slug]
    ref, started = layout(slug), time.time()
    styles = [style] if isinstance(style, str) else style
    images = [a for s in styles for a in ("-i", os.path.join(ROOT, "refs", s + ".png"))]
    subprocess.run(["codex", "exec", "--sandbox", "workspace-write", "-i", ref, *images, "-"],
                   input=(PROMPT if isinstance(style, str) else GROUND).format(what=what),
                   text=True, cwd=ROOT, shell=(os.name == "nt"), check=True)
    made = [p for p in glob.glob(os.path.join(os.path.expanduser("~"), ".codex", "generated_images", "**", "*.png"),
                                 recursive=True) if os.path.getmtime(p) > started]
    if not made:
        print("!!", slug, "Codex made no image")
        return
    out = os.path.join(ROOT, "tools", "art", slug + ".png")
    img = Image.open(max(made, key=os.path.getmtime)).convert("RGB").resize((W, H), Image.LANCZOS)
    if not isinstance(style, str):
        img = register(img, ref)
    img.save(out)
    print("wrote", out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"]
    for slug in args or ABOUT:
        print(layout(slug)) if "--dry" in sys.argv else paint(slug)

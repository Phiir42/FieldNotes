"""Write a picture as the game's own compressed texture (BLP2, DXT1: opaque, 4 bits a pixel).

    python tools/blp.py <picture> [...]     how far each would come out from the original

A painted sheet's tiles are shipped so: a sixth the size of a TGA on disk, and they zip
no worse. DXT1 keeps two colours for each 4 by 4 block (5, 6 and 5 bits of red, green and
blue) and two mixes of them, so each block is fitted along the line its colours lie on,
and a flat block is given the two nearest colours on either side of its own, whose mixes
then stand for shades the 16 bits alone could not: without that, even ground comes out
in bands.
"""
import struct
import sys

import numpy as np
from PIL import Image

BITS = np.array([5, 6, 5])
TOP = (1 << BITS) - 1


def _to8(q):
    """5:6:5 colours as the card widens them to 8 bits."""
    return (q << (8 - BITS)) | (q >> (2 * BITS - 8))


def _down(c):
    """8 bit colours to the nearest 5:6:5."""
    return np.clip(np.rint(c * TOP / 255.0), 0, TOP).astype(np.int64)


def _fit(px, a, b):
    """Blocks' pixels (n, 16, 3) set to the nearest of the four colours two 5:6:5 ends
    (n, 3) give. -> (indices (n, 16), each block's squared error); index 0 is a, 1 is b,
    2 and 3 the mixes nearer a and nearer b."""
    a8, b8 = _to8(a).astype(np.float32), _to8(b).astype(np.float32)
    best = np.full(px.shape[:2], np.inf, np.float32)
    index = np.zeros(px.shape[:2], np.uint8)
    for i, colour in enumerate((a8, b8, (2 * a8 + b8) / 3, (a8 + 2 * b8) / 3)):
        d = ((px - colour[:, None]) ** 2).sum(-1)
        index[d < best] = i
        best = np.minimum(best, d)
    return index, best.sum(-1)


def _refit(px, index):
    """The two ends that suit blocks' pixels best, given which mix each pixel took."""
    w = np.array([1, 0, 2 / 3, 1 / 3], np.float32)[index]            # how much of a is in each
    aa, ab, bb = (w * w).sum(-1), (w * (1 - w)).sum(-1), ((1 - w) ** 2).sum(-1)
    ya, yb = (w[..., None] * px).sum(1), ((1 - w)[..., None] * px).sum(1)
    det = aa * bb - ab * ab
    ok = np.abs(det) > 1e-4
    det = np.where(ok, det, 1)[:, None]
    a = (bb[:, None] * ya - ab[:, None] * yb) / det
    b = (aa[:, None] * yb - ab[:, None] * ya) / det
    return _down(a), _down(b), ok


def dxt1(rgb):
    """An RGB picture (h, w, 3; both multiples of 4) as DXT1 blocks."""
    h, w = rgb.shape[:2]
    px = rgb.reshape(h // 4, 4, w // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3).astype(np.float32)
    mean = px.mean(1)
    # the line a block's colours lie on: its covariance's strongest direction
    d = px - mean[:, None]
    cov = np.einsum("nki,nkj->nij", d, d)
    axis = np.ones((len(px), 3), np.float32)
    for _ in range(8):
        axis = np.einsum("nij,nj->ni", cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-6)
    along = np.einsum("nki,ni->nk", d, axis)
    a = _down(mean + along.max(1)[:, None] * axis)
    b = _down(mean + along.min(1)[:, None] * axis)
    index, err = _fit(px, a, b)
    for _ in range(2):                                                # ends to suit the pixels, pixels to suit the ends
        a2, b2, ok = _refit(px, index)
        index2, err2 = _fit(px, a2, b2)
        better = ok & (err2 < err)
        a[better], b[better], index[better], err[better] = a2[better], b2[better], index2[better], err2[better]
    # a flat block: the 5:6:5 colours just above and just below its own, for their mixes
    low = np.clip(np.floor(mean * TOP / 255.0), 0, TOP).astype(np.int64)
    low = np.where(_to8(low) > mean, np.maximum(low - 1, 0), low)
    high = np.minimum(low + 1, TOP)
    index2, err2 = _fit(px, high, low)
    better = err2 < err
    a[better], b[better], index[better] = high[better], low[better], index2[better]

    def packed(c):
        return (c[:, 0] << 11) | (c[:, 1] << 5) | c[:, 2]
    ca, cb = packed(a), packed(b)
    swap = ca < cb                                                    # the first end the larger: four colours, none clear
    index[swap] = np.array([1, 0, 3, 2], np.uint8)[index[swap]]
    ca, cb = np.where(swap, cb, ca), np.where(swap, ca, cb)
    index[ca == cb] = 0
    bits = (index.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1, dtype=np.uint32)
    out = np.zeros(len(px), np.dtype([("a", "<u2"), ("b", "<u2"), ("i", "<u4")]))
    out["a"], out["b"], out["i"] = ca, cb, bits
    return out.tobytes()


def undo(data, w, h):
    """DXT1 blocks back to an RGB picture, as the card shows them."""
    blocks = np.frombuffer(data, np.dtype([("a", "<u2"), ("b", "<u2"), ("i", "<u4")]))

    def colour(c):
        c = c.astype(np.int64)
        return _to8(np.stack([c >> 11, (c >> 5) & 63, c & 31], -1)).astype(np.float32)
    a, b = colour(blocks["a"]), colour(blocks["b"])
    four = np.stack([a, b, (2 * a + b) / 3, (a + 2 * b) / 3], 1)
    index = (blocks["i"][:, None] >> (2 * np.arange(16, dtype=np.uint32))) & 3
    px = np.take_along_axis(four, index[..., None].astype(np.int64), 1)
    return np.rint(px.reshape(h // 4, w // 4, 4, 4, 3).swapaxes(1, 2).reshape(h, w, 3)).astype(np.uint8)


def save(image, path):
    """A PIL picture (sides multiples of 4; the game wants powers of two) as path, a .blp."""
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    if w % 4 or h % 4:
        raise ValueError("a compressed texture's sides must be multiples of 4: %dx%d" % (w, h))
    data = dxt1(rgb)
    head = 148 + 1024                                                 # the header and an unused palette
    with open(path, "wb") as fh:
        fh.write(b"BLP2" + struct.pack("<I4B2I", 1, 2, 0, 0, 0, w, h))   # DXT, no alpha, no smaller copies
        fh.write(struct.pack("<16I", head, *[0] * 15) + struct.pack("<16I", len(data), *[0] * 15))
        fh.write(bytes(1024) + data)


def load(path):
    """A .blp written by save, as an RGB array."""
    raw = open(path, "rb").read()
    w, h = struct.unpack("<2I", raw[12:20])
    at, size = struct.unpack("<I", raw[20:24])[0], struct.unpack("<I", raw[84:88])[0]
    return undo(raw[at:at + size], w, h)


def psnr(a, b):
    return 10 * np.log10(255 ** 2 / max(((a.astype(np.float32) - b) ** 2).mean(), 1e-9))


if __name__ == "__main__":
    for name in sys.argv[1:]:
        rgb = np.asarray(Image.open(name).convert("RGB"))
        rgb = rgb[:rgb.shape[0] // 4 * 4, :rgb.shape[1] // 4 * 4]
        back = undo(dxt1(rgb), rgb.shape[1], rgb.shape[0])
        print("%s  %.1f dB, furthest %d of 255" % (name, psnr(rgb, back), np.abs(rgb.astype(int) - back).max()))

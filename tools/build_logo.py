"""Arabic title logo, hand-drawn (no font): build_logo.py <game dir> <gfx dump>

The title screen shows the logo twice: as a 2D background (ttl.p2#1/chr/3, tiles placed by the
eighth screen map) and as a 3D model during the intro (ttl.p2#0: title_001 wordmark, title_006 subtitle;
the subtitle stays 3D on the finished screen). The background sheet stays indexed: the game fades it in through
its palette, which a true-colour sheet would ignore.

All coordinates are DS screen pixels (256x192); shapes are drawn SS times larger.
"""
import shutil, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
sys.path.insert(0, str(Path(__file__).parent))
import cells

ROOT = Path(__file__).resolve().parents[1]
ORIG = Path("C:/Games/KH3582_AR/01_original/pristine/1ecf5e7a41a2ae48/nitrofs/ttl/ttl.p2")
SS = 16            # drawing scale
SPIKE = 4.8        # longest the outline reaches past a sharp corner
SHEET, TEX = 4, 8  # scale of the finished tile sheet / 3D textures


# --- pen -----------------------------------------------------------------------------------------
def curve(pts, n=40):
    """Catmull-Rom through (x, y, width) points"""
    p = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    seg = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
           for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack(seg + [p[-1:]])


class Pen:
    def __init__(self, w, h, x0=0, y0=0, grow=1.25):
        self.im = Image.new("L", (int(w * SS), int(h * SS)))
        self.d, self.o = ImageDraw.Draw(self.im), np.array([x0, y0], float)
        self.rim = Image.new("L", self.im.size)  # the letters grown by `grow`, their spikes kept sharp
        self.r, self.grow = ImageDraw.Draw(self.rim), grow

    def poly(self, pts, fill=255):
        self.d.polygon([tuple(q) for q in (np.array(pts, float) - self.o) * SS], fill=fill)

    def blade(self, *pts, nib=None):
        """a stroke whose width runs through the points: 0 is a needle tip. nib: fixed pen angle (degrees)"""
        c = curve(pts)
        xy, w = c[:, :2], np.maximum(c[:, 2:], 0) / 2
        if nib is None:
            g = np.gradient(xy, axis=0)
            n = np.stack([-g[:, 1], g[:, 0]], 1) / np.maximum(np.hypot(*g.T), 1e-6)[:, None]
        else:
            n = np.tile([np.cos(np.radians(nib)), -np.sin(np.radians(nib))], (len(xy), 1))
        a, b = xy + n * w, xy - n * w
        for i in range(len(xy) - 1):
            self.poly([a[i], a[i + 1], b[i + 1], b[i]])

    def shape(self, *pts, fill=255):
        """closed outline; (x, y) is a corner, (x, y, 1) pulls the edge towards itself (quadratic control)"""
        out, k = [], len(pts)
        for i, p in enumerate(pts):
            if len(p) == 2:
                out.append(p)
            else:
                a, c = np.array(pts[i - 1][:2], float), np.array(pts[(i + 1) % k][:2], float)
                q = np.array(p[:2], float)
                out += [tuple((1 - t)**2 * a + 2 * t * (1 - t) * q + t * t * c) for t in np.linspace(0, 1, 24)[1:-1]]
        self.poly(out, fill)
        if fill:
            self.spikes(np.array(out, float))

    def spikes(self, v):
        area = np.sum(v[:, 0] * np.roll(v[:, 1], -1) - np.roll(v[:, 0], -1) * v[:, 1])
        e = np.roll(v, -1, 0) - v
        n = np.stack([e[:, 1], -e[:, 0]], 1) / np.maximum(np.hypot(*e.T), 1e-9)[:, None] * np.sign(area)
        put = lambda q: self.r.polygon([tuple(c) for c in (np.array(q) - self.o) * SS], fill=255)
        corner = np.roll(n, 1, 0) + n
        corner /= np.maximum(np.hypot(*corner.T), 1e-6)[:, None]
        cos = np.maximum((corner * n).sum(1), .02)
        g = np.full(len(v), self.grow)  # thinner towards a needle tip, so that the tip ends at most SPIKE further
        for i in np.nonzero(self.grow / cos > SPIKE)[0]:
            g = np.minimum(g, SPIKE * cos[i] + (self.grow - SPIKE * cos[i]) * np.hypot(*(v - v[i]).T) / 16)
        for i in range(len(v)):
            a, b, k = n[i - 1], n[i], (i + 1) % len(v)
            put([v[i], v[i] + b * g[i], v[k] + b * g[k], v[k]])
            if np.sign(area) * (a[0] * b[1] - a[1] * b[0]) > 0:  # an outer corner
                put([v[i], v[i] + a * g[i], v[i] + corner[i] * min(g[i] / cos[i], SPIKE), v[i] + b * g[i]])

    def mask(self):
        return np.array(self.im) > 127, (np.array(self.im) | np.array(self.rim)) > 127


# --- the wordmark: كينغدم هارتس -------------------------------------------------------------------
X0, Y0, W, H = 24, 48, 208, 80  # part of the screen the wordmark is drawn on

def tooth(p, x, top, w=4.8, lean=1.6, base=92):
    """a letter's tooth: a flame-edged stem ending in a spike"""
    h = base - top
    p.shape((x + lean, top), (x + w * .36, top + h * .5, 1), (x + w * .5, base), (x - w * .5, base),
            (x - w * .5, top + h * .55), (x - w * .5 - 1.8, top + h * .47), (x - .1, top + h * .38, 1))

def dot(p, x, y, r=3.7):
    p.shape((x, y - r), (x + 1.3, y - 1.3, 1), (x + r, y), (x + 1.3, y + 1.3, 1), (x, y + r), (x - 1.3, y + 1.3, 1),
            (x - r, y), (x - 1.3, y - 1.3, 1))

def wordmark():
    p = Pen(W, H, X0, Y0)
    # kaf: arm, belly, and the long blade under the word
    p.shape((219.6, 57.5), (215.2, 70, 1), (213.6, 82), (209, 77, 1), (205.5, 80.5), (210, 84, 1), (216, 87.5),
            (222, 92, 1), (217, 97), (212, 100.5, 1), (207.5, 102), (204.5, 104.5, 1), (206, 108.4), (200, 105.6, 1), (190, 110.5),
            (170, 119.8, 1), (139, 119.6), (168, 116.5, 1), (188, 105.5), (199, 99.5, 1), (204, 95),
            (197, 93.5, 1), (188, 94.4), (188, 89.5), (195, 90, 1), (206, 88.5), (205, 86, 1), (201, 84), (195.5, 79.5, 1),
            (202, 76.4), (213.5, 73.2, 1))
    p.o[0] -= 3.9  # the letters between the two blades, spaced by eye
    # yeh, noon: teeth on a scalloped baseline
    p.shape((185, 89.5), (185, 94.4), (179, 93.4, 1), (174, 97.5), (171, 93.2, 1), (163, 97), (159, 93.2, 1), (152, 96.5),
            (147, 93.2, 1), (139, 94.8), (139, 89.5))
    tooth(p, 180, 77.6)
    dot(p, 185.5, 101.2, 3.3); dot(p, 178.4, 101.2, 3.3)
    tooth(p, 168, 80.5)
    dot(p, 168.3, 76.8, 3.4)
    # ghain: horned knot with its counter
    p.shape((163, 77.5), (159, 86, 1), (155.5, 91), (149.5, 91), (147, 86, 1), (143.5, 77.5), (147, 80.4, 1), (153, 80), (159, 80.4, 1))
    p.shape((157.3, 83), (154.5, 86, 1), (152.6, 88.6), (150.8, 86, 1), (148.6, 83), (153, 83.8, 1), fill=0)
    dot(p, 153, 74.3, 3.6)
    # dal
    p.shape((130.5, 71.5), (133.5, 80, 1), (140, 86), (144, 90, 1), (142, 94.2), (135, 95.5, 1), (131, 98.5), (129, 95, 1), (124.5, 93.5),
            (129, 90.5, 1), (136.5, 90.5), (134, 85, 1), (129, 82), (126.5, 80), (129.5, 77, 1))
    # meem
    p.shape((121.5, 79.5), (122.3, 83, 1), (126, 87), (126.5, 92, 1), (121, 97), (117.5, 95, 1), (115.2, 95.4), (113.4, 100, 1), (113.6, 108),
            (109, 101, 1), (109.6, 93.5), (110, 90.5, 1), (113.5, 90), (113.5, 85, 1))
    p.shape((119.6, 86.4), (122.6, 89.4, 1), (120.2, 92.4), (116.4, 89.8, 1), fill=0)
    p.o[0] += 2.6
    # heh
    p.shape((97.5, 77.6), (99, 80, 1), (103, 80.5), (110.5, 85, 1), (107, 92.5), (104, 96.5, 1), (101, 98), (99, 95, 1), (90, 95), (90, 89.8),
            (94.5, 90, 1), (95, 84), (94, 81.5), (97, 79, 1))
    p.shape((98.8, 82.2), (102.6, 83.5, 1), (103.6, 85.6), (101, 85.4, 1), (98.8, 87.6), (99.4, 85, 1), fill=0)
    p.shape((104.2, 87.8), (104.6, 90, 1), (101.4, 92.2), (99.4, 92, 1), (99.4, 90.6), (101.5, 88, 1), fill=0)
    # alef
    p.shape((90.5, 60.5), (89.8, 68, 1), (90.6, 80), (91, 95), (88, 95.5, 1), (86.5, 99), (85.5, 95, 1), (85.6, 90), (85.6, 73), (83, 71.5), (88.5, 67, 1))
    # reh
    p.shape((82.6, 78.5), (83.4, 84, 1), (82.6, 90), (81, 99, 1), (69.5, 104.5), (76.5, 98, 1), (77.4, 91), (77.4, 85.5), (75, 84), (79.6, 82.5, 1))
    p.o[0] = X0
    # teh, seen, its bowl, and the blade that answers the kaf's
    p.shape((76.8, 88), (77.2, 96), (74, 93.6, 1), (71, 97.2), (67.6, 93.4, 1), (64.4, 97.2), (61, 93.4, 1), (57, 97.6),
            (57, 100.5, 1), (55, 101.6), (67, 108.4, 1), (87, 114), (103, 118.4, 1), (119, 119.6), (90, 120.1, 1), (72, 113), (59.5, 106.6, 1),
            (45.8, 109.8), (49.4, 106.4, 1), (47, 104), (43, 103, 1), (40, 100.5), (38.4, 99.6, 1), (36.5, 100.8), (41.6, 98, 1), (42.2, 90),
            (42, 80.5), (40, 80, 1), (36.6, 82), (39, 76.8, 1), (43, 73.4), (46.4, 69, 1), (48.4, 59.6), (48.6, 72, 1), (46.8, 81),
            (45.6, 93, 1), (49, 95.6), (52.4, 96, 1), (52.4, 88))
    tooth(p, 74.4, 79); dot(p, 77.4, 74.8, 3.3); dot(p, 70.3, 74.8, 3.3)
    tooth(p, 67.7, 81.5, 4.2); tooth(p, 61.2, 81.5, 4.2); tooth(p, 54.5, 79.5, 4.4)
    return p


# --- metal ---------------------------------------------------------------------------------------
def ramp(v, *stops):
    """colour along v: stops are (value, r, g, b)"""
    k = np.array(stops, float)
    return np.stack([np.interp(v, k[:, 0], k[:, c]) for c in (1, 2, 3)], -1)

def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t

OUT, RIM = 1.25, 1.2   # width of the dark outline and of the copper edge
GAP = 110.6            # between the two words

def metal(m, body):
    """RGBA of the wordmark in the original's finish: dark outline, copper edge, silver face, maroon between letters"""
    y = (np.arange(m.shape[0])[:, None] / SS + Y0) * np.ones((1, m.shape[1]))
    x = (np.arange(m.shape[1])[None, :] / SS + X0) * np.ones((m.shape[0], 1))
    din, dout = nd.distance_transform_edt(m) / SS, nd.distance_transform_edt(~m) / SS
    # the plate behind each word: its gaps narrower than a few pixels, at the letters' height only
    plate = body.copy()
    for side in (x < GAP, x >= GAP):
        far = nd.distance_transform_edt(~(body & side)) / SS <= 4
        plate |= (nd.distance_transform_edt(far) / SS >= 4) & (y < 93.5) & side
    plate |= nd.binary_fill_holes(plate) & (y < 97) & (x < GAP)
    gy, gx = np.gradient(nd.gaussian_filter(np.minimum(din, 3.2), SS * .22))
    light = np.clip((-gx * .6 - gy * .8) * SS, -1, 1) * -1  # lit from the upper left
    rgb = ramp(y, (70, 112, 0, 0), (84, 78, 0, 0), (95, 14, 0, 0), (100, 0, 0, 0))
    edge = ramp(y, (72, 126, 4, 0), (86, 104, 10, 2), (95, 26, 4, 2), (99, 4, 2, 3))
    line = nd.distance_transform_edt(plate) / SS
    rgb = mix(rgb, edge, (OUT - line) * 3 + 1)
    rgb = mix(rgb, edge, (OUT * .75 - dout) * 6)
    copper = ramp(1 - np.abs(din / RIM - .5) * 1.6 + light * .45, (0, 104, 20, 2), (.6, 164, 46, 12), (1.0, 188, 62, 18), (1.4, 244, 100, 34))
    copper = mix(copper, copper * .72, (78 - y) / 22)
    face = ramp(y, (62, 66, 74, 78), (76, 92, 98, 104), (82, 128, 130, 144), (89, 176, 178, 188), (96, 216, 219, 221), (103, 238, 238, 238), (112, 255, 255, 255))
    face = face * (1 + .16 * light * np.clip(1.6 - (din - RIM), 0, 1))[..., None]
    ridge = np.clip(1 - np.abs(din - RIM - .25) / .3, 0, 1) * .45
    face = mix(face, ramp(y, (70, 70, 72, 96), (95, 196, 170, 160), (110, 226, 190, 170)), ridge)
    rgb = np.where(m[..., None], mix(copper, face, (din - RIM) * 3 + .5), rgb)
    return np.dstack([np.clip(rgb, 0, 255), plate * 255.]).astype(np.uint8)


def shrink(rgba, size):
    """supersampled picture down to size, colours weighted by alpha"""
    a = rgba[..., 3:] / 255.
    f = [Image.fromarray(c.astype(np.float32)).resize(size, Image.BOX) for c in np.moveaxis(np.dstack([rgba[..., :3] * a, a]), 2, 0)]
    f = np.dstack([np.array(c) for c in f])
    return np.dstack([f[..., :3] / np.maximum(f[..., 3:], 1e-6), f[..., 3:] * 255]).round().clip(0, 255).astype(np.uint8)


# --- the subtitle: 358/2 يومًا ---------------------------------------------------------------------
def subtitle():
    """copperplate italic: written upright, then slanted. Texture pixels (128x32)"""
    p = Pen(128, 32, grow=1.1)
    put = p.poly
    def slant(x0, k=.42, sx=1.):
        p.poly = lambda pts, fill=255: put([(x0 + x * sx + (21 - y) * k, y) for x, y in np.array(pts)], fill)
    def ball(x, y, r):
        p.poly([(x + r * np.cos(a), y + r * np.sin(a)) for a in np.linspace(0, 6.28, 40)])
    slant(56)      # 3
    p.blade((1.2, 9.6, 1.4), (2.2, 7, 1.1), (5, 6, 1.2), (7.4, 8.6, 2.9), (6.4, 11.4, 1.9), (3.6, 12.8, .8))
    p.blade((3.6, 12.8, .8), (6.8, 13.4, 1.8), (8, 16.8, 3), (5.6, 20.2, 1.8), (2.4, 20.9, 1.1), (.2, 18.6, 1.2))
    ball(1.7, 9.7, 1.3); ball(.7, 18.3, 1.4)
    slant(66.5)    # 5
    p.blade((2.4, 6.6, .8), (5, 7.3, 2.4), (9, 6, .4)); p.blade((2.5, 6.6, 1), (2, 9.6, 1.1), (1.6, 12.8, .9))
    p.blade((1.6, 12.8, .8), (4.8, 11.4, 1.6), (7.8, 14.8, 3), (5.8, 19.7, 1.9), (2.2, 20.9, 1.1), (0, 18.6, 1.2))
    ball(.5, 18.3, 1.4)
    slant(77)      # 8
    p.blade((7.4, 9, 1), (6.4, 6.3, 1), (3.6, 6, 1.4), (2.2, 8.8, 2.2), (4.2, 12.2, 3), (6.6, 15.4, 2.8), (6, 19.2, 1.7), (3.4, 21, 1.1),
            (.8, 19, 1.5), (1.4, 15.6, 1.3), (4.4, 12.6, 1), (7, 11, .9), (7.4, 9, 1))
    slant(87.5, .75)  # /
    p.blade((-.4, 23.5, .3), (.4, 14, 1.7), (1.2, 4.5, .3))
    slant(93.5)    # 2
    p.blade((1.4, 9.8, 1.2), (2.4, 7, 1.1), (5.2, 6, 1.3), (7.8, 9, 2.9), (5.6, 14.2, 1.7), (.6, 20.2, .8))
    p.blade((.6, 20.4, .8), (3.4, 19.2, 2.2), (6.4, 20.8, 2.2), (9.2, 18.6, .3))
    ball(1.8, 9.8, 1.3)
    # yeh and its dots, waw, meem-alef, tanween
    slant(6, .42, 1.06)
    p.blade((41.6, 9.8, .2), (41.2, 13, 2.6), (39.8, 16.8, 2.7), (36.4, 18.4, 2.1), (33.2, 17.6, 1.8), (30.8, 17, 1.6), (29, 14.8, 1.5),
            (30.4, 12.4, 1.6), (33, 13, 2.4), (33.6, 16.6, 2.9), (31.6, 21, 2.5), (27, 24.4, 1.9), (20, 25.2, 1.2), (12, 23, .2))
    for x in (41.4, 37.4):
        p.poly([(x, 20.9), (x + 1.8, 22.6), (x, 24.3), (x - 1.8, 22.6)])
    p.blade((21.6, 18, 2), (24.6, 18.6, 1.9), (26.9, 16, 2), (24.6, 13.2, 1.6), (21.6, 14.8, 1.6), (20.6, 18, 2), (17, 18.6, 2.4), (14.4, 16.4, 2.8),
            (13.6, 11, 2.7), (13.8, 5.6, 2.2))
    p.blade((13.2, 5, 2.4), (11.6, 6.6, 1.4), (9.6, 8.4, .1))
    for y in (8, 11):
        p.blade((26.8, y - 1.4, .4), (23.4, y - .1, 1.5), (20.6, y + 1.2, .4))
    return p.mask()[0]

def ruby(m):
    din, dout = nd.distance_transform_edt(m) / SS, nd.distance_transform_edt(~m) / SS
    red = ramp(din, (0, 126, 16, 24), (.3, 190, 20, 30), (.65, 255, 28, 38), (1.4, 255, 44, 52))
    rgb = mix(red, np.full(red.shape, (24, 28, 30.)), dout * SS)
    return np.dstack([rgb, np.clip((1.2 - dout) / .5, 0, 1) * 255])


# --- the 2D background ---------------------------------------------------------------------------
def blocks(path):
    """(screen map, tiles, palette) of the title picture, from the game's own archive"""
    maps, tiles, pals, seen = [], [], [], set()
    for b in cells.blobs(path):
        for magic, out in ((b"RCSN", maps), (b"RGCN", tiles), (b"RLCN", pals)):
            i = b.find(magic)
            while i >= 0:
                size = struct.unpack_from("<I", b, i + 8)[0]
                d = b[i:i + size]
                if len(d) == size > 32 and d not in seen:
                    seen.add(d); out.append(d)
                i = b.find(magic, i + 4)
    pal = np.frombuffer(pals[3][40:552], "<u2").astype(int)
    return (np.frombuffer(maps[7][36:36 + 1536], "<u2").reshape(24, 32) & 1023,
            np.frombuffer(tiles[3][48:], np.uint8)[:384 * 64].reshape(-1, 8, 8),
            np.stack([(pal >> k & 31) * 255 // 31 for k in (0, 5, 10)], 1).astype(np.uint8))

def up(a, k, mode=Image.BICUBIC):
    """float picture k times larger"""
    a = np.atleast_3d(a).astype(np.float32)
    return np.dstack([np.array(Image.fromarray(c).resize((c.shape[1] * k, c.shape[0] * k), mode)) for c in np.moveaxis(a, 2, 0)])

def over(base, rgba, x, y):
    h, w = rgba.shape[:2]
    a = rgba[..., 3:].astype(float) / 255
    base[y:y + h, x:x + w] = base[y:y + h, x:x + w] * (1 - a) + rgba[..., :3] * a

def background(old, heart_a, k):
    """the title picture k times larger with the English wordmark gone, the heart and crown whole"""
    old = old.astype(float)
    yy, xx = np.mgrid[0:192, 0:256]
    a = np.zeros((192, 256)); a[44:172, 65:193] = heart_a / 255.  # the heart texture lies on the picture 1:1 here
    seen = nd.binary_erosion(a > .95) & ((yy < 70) | (yy > 124)) & (old[..., 0] > 200) & (np.ptp(old, axis=2) > 90)
    terms = lambda x, y: np.stack([x**i * y**j for i in range(4) for j in range(4 - i)], -1)
    fit = np.linalg.lstsq(terms(xx[seen] / 256, yy[seen] / 192), old[seen], rcond=None)[0]
    Y, X = (np.mgrid[0:192 * k, 0:256 * k] + .5) / k - .5
    colour = np.clip(terms(X / 256, Y / 192) @ fit, 0, 255)

    crown = np.zeros((192, 256), bool)
    crown[47:68, 116:141] = (np.ptp(old, axis=2) < 75)[47:68, 116:141] & (old.min(2) < 236)[47:68, 116:141]
    label, _ = nd.label(crown); crown = nd.binary_fill_holes(label == np.bincount(label[crown]).argmax())
    # clear the logo's box; the picture's other parts (makers' names, tower, clouds) stay
    clean = old.copy(); box = (yy >= 46) & (yy < 123) & (xx > 28) & (xx < 228) | (a > 0)
    clean[box] = 255
    out = np.clip(up(clean, k), 0, 255)
    soft = lambda m: np.clip((up(nd.gaussian_filter(m, .7), k)[..., 0] - .5) * 3 + .5, 0, 1)
    out = mix(out, colour, soft(a))
    near = nd.distance_transform_edt(~crown, return_indices=True, return_distances=False)
    out = mix(out, np.clip(up(old[tuple(near)], k, Image.LANCZOS), 0, 255), soft(crown * 1.))
    return out

def cut(picture, screen, sheet, k, wiped=(60,)):
    """lay the picture's tiles back into the sheet. A tile shown at several empty places stays the game's"""
    n, count = 8 * k, np.bincount(screen.ravel())
    for ty, tx in np.ndindex(screen.shape):
        t = screen[ty, tx]
        if count[t] == 1:
            sheet[t // 32 * n:(t // 32 + 1) * n, t % 32 * n:(t % 32 + 1) * n] = picture[ty * n:(ty + 1) * n, tx * n:(tx + 1) * n]
        elif t in wiped:  # held a speck of the English letters
            sheet[t // 32 * n:(t // 32 + 1) * n, t % 32 * n:(t % 32 + 1) * n] = picture[0, 0]

def picture_of(screen, sheet, k):
    n = 8 * k
    return np.vstack([np.hstack([sheet[t // 32 * n:(t // 32 + 1) * n, t % 32 * n:(t % 32 + 1) * n] for t in row]) for row in screen])


def main(game, gfx):
    screen, tiles, pal = blocks(ORIG)
    old_index = np.vstack([np.hstack([tiles[t] for t in row]) for row in screen])
    old = pal[old_index]
    tex = lambda n: np.array(Image.open(gfx / f"ttl/ttl.p2#0/tex/{n}@{n}_pl.png").convert("RGBA"))
    art = metal(*wordmark().mask())
    k = SHEET
    scene = background(old, tex("title_000")[..., 3], k)
    word = shrink(art, (W * k, H * k))
    over(scene, word, X0 * k, Y0 * k)
    shared = (np.bincount(screen.ravel())[screen] > 1).repeat(8 * k, 0).repeat(8 * k, 1)
    lost = shared[Y0 * k:(Y0 + H) * k, X0 * k:(X0 + W) * k] & (word[..., 3] > 0)
    for ty, tx in sorted({(int(y) // (8 * k) * 8 + Y0, int(x) // (8 * k) * 8 + X0) for y, x in zip(*np.nonzero(lost))}):
        print("the wordmark leaves its tiles at", tx, ty, lost[(ty - Y0) * k:(ty - Y0 + 8) * k, (tx - X0) * k:(tx - X0 + 8) * k].sum())
    assert not lost.any()

    # the sheet: the game's palette indices. Colour 0 is see-through, so it is never used
    white = int(old_index[0, 0])
    use = pal.copy(); use[0] = use[white]
    holder = Image.new("P", (1, 1)); holder.putpalette(use.tobytes())
    index = np.array(Image.fromarray(scene.round().clip(0, 255).astype(np.uint8)).quantize(palette=holder, dither=Image.FLOYDSTEINBERG))
    index[(index == 0) | (scene.min(2) > 251)] = white
    dump = np.array(Image.open(gfx / "ttl/ttl.p2#1/chr/3.png"))
    sheet = dump.repeat(k, 0).repeat(k, 1)
    assert (picture_of(screen, sheet, k) == old_index.repeat(k, 0).repeat(k, 1)).all()  # the dump and the map agree
    cut(index, screen, sheet, k)
    mod = ROOT / "07_patch/mods/arabic"
    chr_dir, tex_dir = mod / "graphics/ttl/ttl.p2#1/chr", mod / "graphics/ttl/ttl.p2#0/tex"
    chr_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    out = Image.fromarray(sheet, "P"); out.putpalette(pal.tobytes()); out.save(chr_dir / "3.png")

    # the 3D wordmark is the same art in greys, 23 rows higher
    k = TEX
    small = shrink(art, (W * k, H * k))
    small[..., :3] = (small[..., :3].max(2, keepdims=True) * .45 + small[..., :3].min(2, keepdims=True) * .55)
    big = np.zeros((128 * k, 256 * k, 4), np.uint8)
    big[(Y0 - 23) * k:(Y0 - 23 + H) * k, X0 * k:(X0 + W) * k] = small
    Image.fromarray(big).save(tex_dir / "title_001@title_001_pl.png")
    sub = shrink(ruby(subtitle()), (128 * k, 32 * k))
    Image.fromarray(sub).save(tex_dir / "title_006@title_006_pl.png")
    shutil.copytree(mod, game / "mods/arabic", dirs_exist_ok=True)

    # side by side, as the title screen puts them together (subtitle's place measured on a screenshot)
    new = pal[picture_of(screen, sheet, SHEET)]
    views = []
    for base, words in ((up(old, SHEET, Image.NEAREST), tex("title_006")), (new.astype(float), sub)):
        base = base.astype(float).copy()
        over(base, np.array(Image.fromarray(words).resize((519, 111), Image.LANCZOS)), 262, 366)
        views.append(base[100:680, 80:944])
    Image.fromarray(np.vstack([views[0], np.full((12, 864, 3), 90.), views[1]]).astype(np.uint8)).save(ROOT / "08_qa/shots/logo_compare.png")
    print("OK: sheet", sheet.shape, "palette colours used", len(np.unique(sheet)))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

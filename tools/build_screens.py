"""Arabic in place of the words painted in the player's screens (menus, pause, missions, results, shop).
Works on the game's own tiles, so palettes and animations stay. build_screens.py <game dir>"""
import re, struct, sys
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent))
import arfont, build_text as bt, nftr, ngfx, p2

ORIG = Path("C:/Games/KH3582_AR/01_original/pristine/1ecf5e7a41a2ae48/nitrofs")
FONTS = {"10": nftr.load(str(bt.SRC / "nitrofs/text/font_eu_10.nftr")), "8": nftr.load(str(bt.SRC / "nitrofs/text/font_eu_08.nftr"))}
for f in FONTS.values():
    if 0xFE8D not in f["cmap"]:
        arfont.extend(f)
FONTS["B"] = arfont.title_font(nftr.load(str(bt.SRC / "nitrofs/text/font_eu_10.nftr")))
FONTS["B"]["widths"][FONTS["B"]["cmap"][0x20]] = (0, 1, 5)  # a narrower blank: the headers are short
WORDS = {}

def mask(font, label):
    im = np.array(nftr.draw(FONTS[font], WORDS[label]).convert("L")) > 127
    ys, xs = np.nonzero(im)
    return im[:, xs.min():xs.max() + 1]

def colours(area, bg, edge=None):
    """-> (ink of each row, edge colour or None, "outline" / "shadow" / None, box of the old word)"""
    text = area != bg
    ys, xs = np.nonzero(text)
    box = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    boxes = {}
    for v, n in Counter(area[text].tolist()).items():
        y, x = np.nonzero(text & (area == v))
        boxes[int(v)] = (x.min(), y.min(), x.max() + 1, y.max() + 1, n)
    kind = "outline" if edge is not None else None
    if edge is None and len(boxes) > 1:
        out = [v for v, b in boxes.items() if b[0] == box[0] and b[2] == box[2] and
               all(o[0] > b[0] and o[2] < b[2] for u, o in boxes.items() if u != v and o[4] > b[4] // 4)]
        low = [v for v, b in boxes.items() if b[2] == box[2] and b[0] > box[0]]
        if out:
            edge, kind = max(out, key=lambda v: boxes[v][4]), "outline"
        elif low:
            edge, kind = max(low, key=lambda v: boxes[v][4]), "shadow"
    inks = []
    for y in range(area.shape[0]):
        c = Counter(v for v in area[y][text[y]].tolist() if v != edge)
        inks.append(c.most_common(1)[0][0] if c else None)
    known = [i for i, v in enumerate(inks) if v is not None]
    inks = [inks[min(known, key=lambda k: abs(k - y))] for y in range(len(inks))]
    return inks, edge, kind, box

def relabel(idx, label, rect=None, font="10", align="c", dy=0, ink=None, edge=None, kind=None, bgx=None, bg=None, light=None, middle=False, margin=2):
    """the word inside rect of the picture replaced; bg of each row is its colour at bgx (rect's first column), or bg"""
    x0, y0, x1, y1 = rect or (0, 0, idx.shape[1], idx.shape[0])
    out, area = idx.copy(), idx[y0:y1, x0:x1]
    bg = np.full_like(area, bg) if bg is not None else np.repeat((idx[y0:y1, bgx] if bgx is not None else area[:, 0])[:, None], x1 - x0, 1)
    inks, e, k, box = colours(area, bg, edge)
    if light is not None and edge is None and ink is None:  # the palette is known: the word is its lightest colour, the rim its darkest
        used = Counter(area[area != bg].tolist())
        used = [v for v, n in used.items() if n > 5]
        ink, e = max(used, key=lambda v: light[v]), min(used, key=lambda v: light[v])
        k = (kind or ("outline" if font == "B" else "shadow")) if light[e] * 2 < light[ink] else None
    inks, e, k = [ink] * len(inks) if ink is not None else inks, e, kind or k
    out[y0:y1, x0:x1] = bg
    if not label:
        return out
    m = mask(font, label)
    ys = np.nonzero(m.any(1))[0]
    h, w = y1 - y0, m.shape[1]
    room = x1 - x0 - 2 * (k == "outline") - (k == "shadow")
    assert w <= room, (label, "too wide", w, room)
    x = {"c": (box[0] + box[2] - w) // 2, "l": box[0], "r": box[2] - w, "R": x1 - x0 - w - margin, "C": (x1 - x0 - w) // 2}[align]
    x = min(max(x, k == "outline"), x1 - x0 - w - (k is not None))
    y = box[1] - 1 if font == "10" and not middle else (h - (ys[-1] - ys[0] + 1)) // 2 - ys[0]
    y = min(max(y + dy, -ys[0]), max(h - 1 - ys[-1], -ys[0]))
    pts = [(yy + y, xx + x) for yy, xx in zip(*np.nonzero(m)) if 0 <= yy + y < h]
    around = {"outline": [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)], "shadow": [(0, 1), (1, 0), (1, 1)]}.get(k, [])
    for yy, xx in pts:
        for a, b in around:
            if 0 <= yy + a < h and 0 <= xx + b < x1 - x0:
                out[y0 + yy + a, x0 + xx + b] = e
    for yy, xx in pts:
        out[y0 + yy, x0 + xx] = inks[yy]
    return out

class Sheet:
    """one graphics block of a file; the changed pictures are written back together"""
    def __init__(self, blob, char=0, screen=None, pal=0, bank=0):
        self.start = [m.start() for m in re.finditer(b"RAHC", blob)][char] - 16
        self.blob, self.g = blob, ngfx.Gfx(blob[self.start:], cells=blob, palette=blob[[m.start() for m in re.finditer(b"TTLP", blob)][pal]:] if pal else blob, screen=screen or blob)
        self.known, self.bank = b"TTLP" in blob, bank
        self.first = self.g.tiles.copy()
        self.shots, self.tiles = [], {}

    def picture(self, spots, edits):
        now, self.g.tiles = self.g.tiles, self.first
        old, banks = self.g.get(spots)
        self.g.tiles = now
        new = old.copy()
        for args, kw in edits:
            if self.known and "light" not in kw:
                x0, y0, x1, y1 = args[1] if len(args) > 1 and args[1] else (0, 0, old.shape[1], old.shape[0])
                bank = Counter(banks[y0:y1, x0:x1].ravel().tolist()).most_common(1)[0][0] if self.g.bpp == 4 else 0
                kw = dict(kw, light=self.g.pal.astype(int).sum(1)[bank * 16:])
            new = relabel(new, *args, **kw)
        done = {}
        for t, x, y, p, f in spots:
            a = new[y:y + 8, x:x + 8]
            if t < self.g.n and (a != old[y:y + 8, x:x + 8]).any():
                a = a[::-1 if f & 2 else 1, ::-1 if f & 1 else 1]
                if t in self.tiles and (self.tiles[t] != a).any() or t in done and (done[t] != a).any():
                    print("  SHARED TILE", t, [e[0][0] for e in edits], (x, y))
                done[t] = a.copy()
        self.tiles.update(done)
        for t, a in done.items():
            self.g.tiles[t] = a
        self.shots.append((spots, old))

    def move(self, n, dy):
        """a cell's sprites drawn lower"""
        b = self.g.b
        i = b.find(b"KBEC")
        count, attr, off = struct.unpack_from("<HHI", b, i + 8)
        base, step = i + 8 + off, 16 if attr & 1 else 8
        objs, _, oam = struct.unpack_from("<HHI", b, base + n * step)
        for k in range(objs):
            at = base + count * step + oam + 6 * k
            b[at] = b[at] + dy & 255

    def cells(self, n, *edits):
        self.picture(list(self.g.spots(self.g.cells[n])), edits)

    def raw(self, edits, cols=32):
        self.picture([(t, t % cols * 8, t // cols * 8, self.bank, 0) for t in range(self.g.n)], edits)

    def cell(self, n, *args, **kw):
        self.picture(list(self.g.spots(self.g.cells[n])), [(args, kw)])

    def map(self, screens, n, *edits):
        """a screen (the n-th of a member's tile maps) that shows this sheet"""
        self.g.screen = self.g._screen(screens[[m.start() for m in re.finditer(b"NRCS", screens)][n]:])
        self.picture(list(self.g.screen_spots()), edits)

    def bytes(self):
        return self.blob[:self.start] + self.g.data()

    def views(self):
        for spots, old in self.shots:
            now, self.g.tiles = self.g.tiles, self.first
            a = self.g.image(spots)
            self.g.tiles = now
            yield a, self.g.image(spots)

SMALL = dict(font="8", edge=1, bg=0)
JOBS = []
MID = dict(middle=True)

def job(path, member=None, char=0, pal=0, bank=0):
    def add(f):
        JOBS.append((path, member, char, pal, bank, f))
        return f
    return add

@job("pause/pausebg_en.pbg.z")
def _(s):
    e = [(("توقف", (22, 2, 76, 14), "B"), dict(edge=None))]
    for y in (20, 36):
        for word, x0, x1 in (("متابعة", 12, 70), ("تخطي", 84, 140), ("انسحاب", 148, 204)):
            e.append(((word, (x0, y - 1, x1, y + 10)), MID))
    e += [(("نعم", (212, 19, 250, 30)), MID), (("لا", (212, 35, 250, 46)), MID), (("نعم", (4, 51, 60, 62)), MID),
          (("لا", (68, 51, 124, 62)), MID), (("هل أنت متأكد؟", (166, 50, 240, 63)), {})]
    s.raw(e)

@job("gameover/gameoverbg_en.pbg.z", bank=1)
def _(s):
    e = []
    for x0, x1, top, word in ((17, 110, 0, "متابعة"), (17, 110, 48, "انسحاب"), (33, 95, 96, "لا"),
                              (137, 230, 0, "خفض التحدي"), (153, 215, 48, "نعم")):
        for y in (12, 28, 44):
            e.append(((word, (x0, top + y - 1, x1, top + y + 10)), MID))
    s.raw(e + [(("هل أنت متأكد؟", (150, 106, 230, 120)), {}), (("اضغط", (150, 121, 198, 134)), {})])

@job("ev/hint_en.z")
def _(s):
    s.cell(0, "ذكرى مجسمة", (10, 1, 107, 9), "8", bgx=9); s.cell(3, "الزمن متوقف", (10, 1, 107, 9), "8", bgx=9)

@job("UI/cal/cl_hrt_en.pobj.z")
def _(s):
    s.cell(1, "اليوم", None, "B", dy=4)

MENU = ["المهام المجسمة", "اللوحات", "الملفات", "الإعدادات", "الحفظ", "شاشة العنوان", "نعم", "لا", "المتجر", "الشخصية", "إعداد المهمة",
        "الدروس", "المهمات العادية", "التحديات", None, "يوميات روكسس", "ملفات الأعداء"]
@job("UI/cm/cmo_en.p2", 1)
def _(s):
    s.cell(11, "القائمة", None, "B", "l", ink=253, edge=1, bg=0); s.cell(12, "القائمة", None, "B", "l", ink=253, edge=1, bg=0)
    for first in (14, 32, 48):
        words = MENU if first == 14 else [w for w in MENU if w not in ("نعم", "لا")]
        for n, w in enumerate(words, first):
            if w:
                s.cell(n, w, align="c" if w in ("نعم", "لا") else "R", margin=8, dy=-1)
    s.cell(0, "المال", align="l", **SMALL); s.cell(1, "نقاط القلوب", align="l", **SMALL)
    s.move(0, 2); s.move(1, 2)  # the taller Arabic letters touched the line above
    s.cell(63, "اليوم", **SMALL)

@job("UI/cm/cmo_en.p2", 2)
def _(s):
    for n in range(1, 5):
        s.cell(n, "القدرات", (26, 3, 65, 14), **MID)
    for n in range(5, 9):
        s.cell(n, "الصفات", (24, 3, 58, 14), **MID)
    for n, w in zip(range(21, 25), ("مبتدئ", "عادي", "متمرس", "طور المهمات")):
        s.cell(n, w)
    s.cell(20, "الصعوبة", (7, 4, 60, 12), "8", edge=1, bg=0)

@job("UI/cm/cmo_en.p2", 3)
@job("UI/cm/sav_o_000.pobj.z")
def _(s):
    for n, w in {26: "المال", 27: "الوقت", 40: "مبتدئ", 41: "عادي", 42: "متمرس", 43: "حرج", 44: "لا بيانات"}.items():
        s.cell(n, w, **SMALL)
    s.cell(38, "اليوم", None, "B", bg=0, dy=1)

@job("UI/cm/cmo_en.p2", 9)
def _(s):
    s.cells(8, (("أتتخطى بقية المهمات", (8, 10, 216, 26), "10", "R"), {}), (("وتقدم التاريخ؟", (8, 26, 216, 40), "10", "R"), {}))
    s.cell(9, "أتنطلق في هذه المهمة؟", (8, 10, 216, 26), "10", "R")
    for n in range(10, 15): s.cell(n, "نعم", (20, 2, 70, 13), **MID)
    for n in range(15, 20): s.cell(n, "لا", (20, 2, 70, 13), **MID)

@job("UI/cm/cmo_en.p2", 8)
def _(s):
    s.cell(0, "الإنجاز", align="l", **SMALL); s.cell(1, "المرتبة", align="l", **SMALL)

@job("UI/cm/cmo_en.p2", 5)
@job("UI/cm/cmo_en.p2", 7)
def _(s):
    s.cell(0, "جديد", **SMALL); s.cell(1, "جديد", **SMALL); s.cell(2, "يوم", **SMALL)

@job("UI/cm/cmo_en.p2", 4)
@job("UI/cm/cmo_en.p2", 6)
def _(s):
    s.cell(0, "يوم", **SMALL)

@job("UI/cm/cmo_en.p2", 0)
def _(s):
    s.cell(0, "الكل", **SMALL); s.cell(1, "جديد", **SMALL); s.cell(2, "جديد", **SMALL)

@job("UI/srslt/res_en.p2", 0)
def _(s):
    s.cell(0, "جديد", **SMALL); s.cell(1, "جديد", **SMALL); s.cell(3, "المال", align="l", **SMALL); s.cell(4, "الخبرة", align="l", **SMALL)
    s.cell(5, "أتغلق ملخص المهمة؟", (8, 10, 216, 28), "10", "R"); s.cell(6, "انتظر من فضلك...", (8, 10, 216, 28), "10", "R")
    for n in range(7, 12): s.cell(n, "نعم", (20, 4, 70, 14), **MID)
    for n in range(12, 17): s.cell(n, "لا", (20, 4, 70, 14), **MID)

@job("UI/srslt/res_en.p2", 1)
def _(s):
    for n, w in {2: "نوع المهمة", 7: "مقياس المهمة", 8: "نقاط القلوب", 9: "وقت الإنجاز", 10: "الضرر", 11: "إصابات تلقيتها", 12: "الهجمات",
                 13: "الأخطاء", 14: "القفزات", 15: "نقاط المهمة", 16: "المال", 17: "الخبرة", 18: "المال"}.items():
        s.cell(n, w, align="l", **SMALL)
    for n, w in {3: "اكتملت المهمة", 4: "عادية", 5: "تحد", 6: "طور المهمات", 20: "مستوى جديد", 24: "رقم جديد"}.items():
        s.cell(n, w, align="r", **SMALL)

@job("UI/cm/cm.p2", 3)
def _(s):
    s.map(s.all[5], 0, (("الإعدادات", (1, 1, 72, 15), "B", "l"), {}))

@job("UI/cm/cm.p2", 22)
def _(s):
    s.map(s.all[21], 0, (("المهمات", (1, 1, 72, 15), "B", "l"), {}), (("العالم", (2, 44, 60, 52), "8"), {}))

@job("UI/cm/cm.p2", 67)
def _(s):
    s.map(s.all[66], 0, (("الدروس", (1, 1, 72, 15), "B", "l"), {}))

@job("UI/cm/cm.p2", 20)
def _(s):
    s.map(s.all[19], 0, (("مقياس المكافأة", (84, 12, 168, 21), "8", "l"), dict(bgx=180)))
    s.map(s.all[19], 9, (("الملخص", (12, 2, 64, 14)), MID), (("الأهداف", (92, 2, 144, 14)), MID), (("المكافآت", (172, 2, 224, 14)), MID),
          (("الملخص", (12, 18, 64, 30)), MID), (("الأهداف", (92, 18, 144, 30)), MID), (("المكافآت", (172, 18, 224, 30)), MID))
    s.map(s.all[19], 13, (("يوم", (5, 4, 30, 13), "8"), {})); s.map(s.all[19], 14, (("يوم", (5, 4, 30, 13), "8"), {}))

@job("UI/newgame/res.p2", 0)
def _(s):
    s.map(s.all[0], 0, (("لعبة جديدة", (1, 1, 76, 15), "B", "l"), {}))

@job("UI/load/lod_b_000.pbg.z", bank=1)
def _(s):
    s.picture([(16 + i, i * 8, 0, s.bank, 0) for i in range(8)] + [(35 + i, i * 8, 8, s.bank, 0) for i in range(8)], [(("تحميل", (1, 1, 60, 15), "B", "l"), {})])

@job("UI/cm/cm_sv_00.pbg.z", bank=1)
@job("UI/cm/sav_b_000.pbg.z", bank=1)
def _(s):
    s.picture([(16 + i, i * 8, 0, s.bank, 0) for i in range(8)] + [(35 + i, i * 8, 8, s.bank, 0) for i in range(8)], [(("الحفظ", (1, 1, 60, 15), "B", "l"), {})])

@job("mrslt/data", 0, 2)
def _(s):
    s.map(s.all[0], 3, (("المراجعة", (1, 1, 92, 15), "B", "l"), {}))

@job("UI/shop/res.p2", 0, 1, pal=1)
def _(s):
    for n, w in zip(range(19, 24), ("المتجر", "شراء", "بيع", "تركيب", "الهدايا")):
        s.map(s.all[0], n, ((w, (1, 1, 71 if n == 22 else 66, 15), "B", "l"), {}))
    for n in (24, 25, 27):
        e = [(("المال", (6, 5, 60, 14), "8", "l"), dict(dy=1)), (("نقاط القلوب", (6, 24, 74, 32), "8", "l"), {})]
        if n == 25: e.append((("المخزون", (92, 28, 145, 37), "8"), dict(dy=1)))
        if n == 27: e.append((("سجل المهمات", (108, 10, 226, 19), "8"), dict(dy=1)))
        s.map(s.all[0], n, *e)

    s.map(s.all[0], 26, (("المكونات", (50, 8, 146, 16), "8"), {}), (("معك", (157, 13, 183, 22), "8"), {}))

@job("UI/shop/res_i18n.p2", 5)
def _(s):
    s.cell(0, "الكل", **SMALL)
    for n in range(1, 5): s.cell(n, "جديد", **SMALL)
    s.cell(5, "حصلت على لوحة!", align="C", **SMALL); s.cell(6, "حصلت على هدية!", align="C", **SMALL); s.cell(8, "نفدت الكمية", **SMALL)

HINTS = {10: "㍉ أمسك اللوحة  ㌔ خروج", 11: "㌍㌦㌣ تركيب تلقائي للوحات", 12: "㍉ ركب اللوحة  ㌔ أعدها", 13: "㌶㍑㍗ القائمة الفرعية",
         14: "㌶㍑㍗ متابعة التركيب", 15: "مرر اللوحات لتركيبها أو نزعها.", 16: "㌢ بدل بين الصفات والقدرات", 17: "㌢+㌃ تنقل في نافذة القدرات"}
@job("UI/cm/cmo_en.p2", 2)
def _(s):
    for n, w in HINTS.items():
        s.cell(n, w, align="R", margin=8)

@job("UI/btl/en/bl001.NCGR.z")
def _(s):
    s.raw([(("مقياس المهمة", (13, 24, 88, 32), "8", "l"), dict(kind="none")), (("المنطقة", (12, 35, 54, 44), "8"), dict(kind="none")), (("العالم", (76, 35, 118, 44), "8"), dict(kind="none")),
           (("اكتملت المهمة", (0, 48, 88, 56), "8", "l"), dict(bgx=87, kind="none")), (("الهدف", (200, 44, 248, 52), "8"), dict(kind="none"))])

# words that fly over the field: textures, replaced through the mod's graphics folder
FLYING = [("ba/ef/_c_en.z/tex/completed1b@completed1b_pl", None, "B", (32, 32)), ("ba/ef/_c_en.z/tex/completed2b@completed2b_pl", None, "B", (32, 32)),
          ("ba/ef/_c_en.z/tex/completed3b@completed3b_pl", "المهمة", "B", (64, 16)), ("ba/ef/_c_en.z/tex/completed4b@completed4b_pl", "اكتملت", "B", (64, 16)),
          ("ba/ef/mi_en.p.z/tex/miss4@miss4_pl", "أخطأ", "10", (32, 16)),
          ("UI/hcnt/arc_en#0/tex/bonus@bonus_pl", "مكافأة", "10", (64, 16)), ("UI/hcnt/arc_en#1/tex/chain@chain_pl", "تتابع!", "10", (64, 16))]
GLOW = {"مكافأة": ((60, 250, 255), (0, 150, 230)), "تتابع!": ((255, 240, 140), (255, 130, 70))}

def flying(game):
    shots = []
    for name, word, font, (w, h) in FLYING:
        im = Image.new("RGBA", (w, h))
        if word:
            m = mask(font, word)
            m = m[m.any(1)]
            assert m.shape[1] <= w - 2 and m.shape[0] <= h - 2, word
            x, y = (w - m.shape[1]) // 2, (h - m.shape[0]) // 2
            top, low = GLOW.get(word, ((255, 255, 255),) * 2)
            rim = (*low, 110) if word in GLOW else (0, 0, 0, 255)
            pts = [(int(b) + x, int(a) + y) for a, b in zip(*np.nonzero(m))]
            for px, py in pts:
                for d in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
                    im.putpixel((px + d[0], py + d[1]), rim)
            for px, py in pts:
                t = (py - y) / max(m.shape[0] - 1, 1)
                im.putpixel((px, py), (*(int(a + (b - a) * t) for a, b in zip(top, low)), 255))
        for root in (Path("07_patch/mods/arabic"), game / "mods/arabic"):
            out = root / "graphics" / (name + ".png")
            out.parent.mkdir(parents=True, exist_ok=True)
            im.save(out)
        shots.append(im)
    sheet = Image.new("RGB", (400, 34), (0, 90, 120)); x = 0
    for im in shots:
        sheet.paste(im, (x, 0), im); x += im.width + 4
    sheet.resize((1600, 136), 0).save("08_qa/shots/flying.png")

def main():
    game, tables, files, views = Path(sys.argv[1]), {}, {}, []
    text = Path(__file__).read_text(encoding="utf-8").split("\nJOBS = []")[1].split("\ndef main")[0]
    words = sorted({w for w in re.findall('"([^"\\n]*)"', text) if re.search("[\u0600-\u06ff]", w)})
    WORDS.update(zip(words, bt.shape(words), strict=True))
    for path, member, char, pal, bank, draw in JOBS:
        if path not in files:
            d = (ORIG / path).read_bytes()
            files[path] = [d, p2.unpack(d) if d[:2] == b"P2" else [p2.dd.decompress_nitro(d)[1]]]
        parts, k = files[path][1], member or 0
        s = Sheet(parts[k], char, pal=pal, bank=bank)
        s.all = parts
        draw(s)
        parts[k] = s.bytes()
        print(path, k, len(s.tiles), "tiles")
        views += [(f"{path[-14:]}#{k}", a, b) for a, b in s.views()]
    data = game / "data/extracted/1ecf5e7a41a2ae48/nitrofs"
    for path, (d, parts) in files.items():
        new = p2.pack(d, parts) if d[:2] == b"P2" else bt.lz11_store(parts[0])
        again = p2.unpack(new) if d[:2] == b"P2" else [p2.dd.decompress_nitro(new)[1]]
        assert again == parts, path
        (data / path).write_bytes(new)
    flying(game)
    x = y = h = 0
    out = Image.new("RGB", (900, 6000), (60, 60, 60)); draw = ImageDraw.Draw(out); last = None
    for name, a, b in views:
        a, b = (i.crop((0, 0, 256, min(i.height, 170 if "over" in name else 72))) if i.height > 128 else i for i in (a, b))
        if x + a.width * 2 + 12 > 900 or name != last: x, y, h = 0, y + h + 4, 0
        if name != last: draw.text((0, y), name, (255, 255, 0)); y += 12; last = name
        out.paste(a, (x, y)); out.paste(b, (x + a.width + 2, y)); x += a.width * 2 + 12; h = max(h, a.height)
    out = out.crop((0, 0, 900, y + h + 4)); out.save("08_qa/shots/screens.png"); print("OK", len(files), "files", out.size)

if __name__ == "__main__":
    main()

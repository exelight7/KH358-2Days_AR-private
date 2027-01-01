"""Arabic title buttons: a graphics mod with the redrawn tile sheet. build_art.py <game dir> <gfx dump>"""
import shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import arfont, build_text as bt, cells, nftr, tiles

ROOT = Path(__file__).resolve().parents[1]
ORIG = Path("C:/Games/KH3582_AR/01_original/pristine/1ecf5e7a41a2ae48/nitrofs")
game, gfx = Path(sys.argv[1]), Path(sys.argv[2])
# cell -> label; each pair is the selected (red) and idle (grey) button
LABELS = {4: "طور القصة", 6: "طور المهمات", 8: "لعبة جديدة", 10: "متابعة", 12: "طور القصة",
          14: "طور المهمات", 16: "دار العرض", 18: "لعب فردي", 20: "لعب جماعي"}
# cells with the same art behind a shorter English label: (donor, first x where the donor is clean)
DONOR = {4: (18, 50), 8: (18, 50), 14: (18, 50), 6: (10, 80), 16: (10, 80), 20: (10, 80)}
END = 114
TITLE, TOP = arfont.title_font(nftr.load(str(bt.SRC / "nitrofs/text/font_eu_10.nftr"))), 10

def inpaint(rgb, mask):
    """fill masked pixels (and their right/lower shadow) from the known neighbours, inwards"""
    hole = mask.astype(bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1)):
        hole |= np.roll(mask.astype(bool), (dy, dx), (0, 1))
    out = rgb.astype(float)
    while hole.any():
        done = []
        for y, x in zip(*np.nonzero(hole)):
            near = [out[j, i] for j in range(y - 1, y + 2) for i in range(x - 1, x + 2)
                    if 0 <= j < hole.shape[0] and 0 <= i < hole.shape[1] and not hole[j, i]]
            if near:
                done.append((y, x, np.mean(near, 0)))
        for y, x, v in done:
            out[y, x], hole[y, x] = v, False
    return out.astype(np.uint8)


sheet = Image.open(gfx / "ttl/ttl.p2#2/chr/0.png").convert("RGBA")
bank = next(cells.banks(ORIG / "ttl/ttl.p2"))
old = {n: tiles.cell_picture(sheet, bank[n]) for n in range(4, 22)}
shots, cleaned = [], {}
for base, label in LABELS.items():
    for n in (base, base + 1):
        art = old[n].copy()
        px = art.load()
        donor, clean = DONOR.get(base, (None, END))
        if base == 12:
            # textured art: inpaint only the English letters (the pixels cell 4 shares, same label)
            # the letters are exactly where cell 4 (same label, same place) differs from its clean bar
            c4 = n - 8
            diff = np.abs(np.array(old[c4].convert("RGB"), int) - np.array(cleaned[c4].convert("RGB"), int)).sum(2) > 24
            keep = np.zeros_like(diff); keep[11:22, 14:110] = 1
            rgb = np.array(old[n].convert("RGB"))
            rgb[:23] = inpaint(rgb[:23], (diff & keep)[:23])  # row 23 is the bar's grey edge: not a neighbour
            art = Image.fromarray(rgb).convert("RGBA")
            px = art.load()
        else:
            for x in range(14, 50 if base == 18 else END):
                for y in range(11, 22):
                    px[x, y] = old[donor + n - base].getpixel((x, y)) if x >= clean else old[n].getpixel((x, 22))
        cleaned[n] = art.copy()
        mask = nftr.draw(TITLE, bt.shape([label])[0]).convert("L")
        mask = mask.crop((0, 0, mask.getbbox()[2], mask.height))
        for dx, dy, shade in ((1, 1, 0.4), (0, 0, None)):
            for x in range(mask.width):
                for y in range(mask.height):
                    if mask.getpixel((x, y)) > 127 and TOP + y + dy < 23:
                        r, g, b, a = px[16 + x + dx, TOP + y + dy]
                        px[16 + x + dx, TOP + y + dy] = (int(r * shade), int(g * shade), int(b * shade), 255) if shade else (255, 255, 255, 255)
        assert 16 + mask.width <= END, label  # the bullet stays left: the game blinks its cursor square there
        shots.append(art)
        # write the picture back over the cell's own tiles
        x0, y0 = min(o[0] for o in bank[n]), min(o[1] for o in bank[n])
        for x, y, w, h, tile, _, _ in bank[n]:
            tiles.put_back(sheet, tile // 2, [(0, 0, w, h)], art.crop((x - x0, y - y0, x - x0 + w, y - y0 + h)))
assert all(tiles.cell_picture(sheet, bank[base]).tobytes() == shots[i * 2].tobytes() for i, base in enumerate(LABELS))

mod = ROOT / "07_patch/mods/arabic"
out = mod / "graphics/ttl/ttl.p2#2/chr/0.png"
out.parent.mkdir(parents=True, exist_ok=True)
sheet.save(out)
shutil.copytree(mod, game / "mods/arabic", dirs_exist_ok=True)
view = Image.new("RGBA", (136 * 2 + 8, 26 * 9), (0, 120, 0, 255))
for i, p in enumerate(shots):
    view.paste(p, (i % 2 * 144, i // 2 * 26))
view.resize((view.width * 4, view.height * 4), Image.NEAREST).save(ROOT / "08_qa/shots/title_buttons.png")
print("OK", len(shots), "buttons")

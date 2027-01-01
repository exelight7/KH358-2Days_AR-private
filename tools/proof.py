"""Paint Arabic (game glyphs grid) over original screenshots and show original | arabic side by side."""
import subprocess, sys
from PIL import Image, ImageDraw
import nftr, arfont

FONT = "01_original/0.1.5/data/extracted/1ecf5e7a41a2ae48/nitrofs/text/font_eu_10.nftr"
font = arfont.extend(nftr.load(FONT))

def shape(s):
    return subprocess.run([sys.executable, "tools/vendor/game-arabization/ar_shape.py", "--mode", "visual",
                           "--harakat", "strip", s], capture_output=True, encoding="utf-8", check=True).stdout.rstrip("\n")

def text(img, s, scale, color, shadow, y, left=None, right=None, center=None):
    idx = [font["cmap"][ord(c)] for c in shape(s)]
    w = sum(font["widths"][i][2] for i in idx)
    x = left if left is not None else right - w * scale if right is not None else center - w * scale / 2
    d = ImageDraw.Draw(img)
    for off, col in ((1, shadow), (0, color)):
        if col is None: continue
        pen = x
        for i in idx:
            for gy, row in enumerate(font["glyphs"][i]):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        px, py = pen + (gx + off) * scale, y + (gy + off) * scale
                        d.rectangle([px, py, px + scale - 1, py + scale - 1], fill=col)
            pen += font["widths"][i][2] * scale

def wipe(img, box):
    """repaint each row of the box with the colour just left of it"""
    for y in range(box[1], box[3]):
        ImageDraw.Draw(img).line([box[0], y, box[2], y], fill=img.getpixel((box[0] - 1, y)))

def pair(orig, new, out):
    c = Image.new("RGB", (orig.width * 2 + 12, orig.height), (255, 0, 255))
    c.paste(orig, (0, 0)); c.paste(new, (orig.width + 12, 0)); c.save(out)

# New Game screen (window is 3x the DS picture)
o = Image.open("08_qa/shots/orig_newgame.png").convert("RGB"); n = o.copy()
white, dark = (255, 255, 255), (20, 20, 20)
wipe(n, (452, 46, 684, 80));  text(n, "راجع اختيارك.", 3, white, dark, 46, right=680)
wipe(n, (272, 200, 430, 232)); text(n, "الصعوبة", 3, white, None, 200, center=346)
wipe(n, (240, 282, 460, 314)); text(n, "النمط العادي", 3, white, (60, 0, 0), 282, center=347)
wipe(n, (20, 436, 460, 472));  text(n, "أتبدأ لعبة جديدة بهذه الصعوبة؟", 3, white, dark, 436, right=665)
wipe(n, (180, 494, 250, 526)); text(n, "نعم", 3, white, (60, 0, 0), 494, center=213)
wipe(n, (452, 494, 510, 526)); text(n, "لا", 3, white, dark, 494, center=480)
pair(o, n, "08_qa/shots/proof_newgame.png")

# Axel dialogue
o = Image.open("08_qa/shots/orig_axel.webp").convert("RGB"); n = o.copy()
wipe(n, (366, 648, 800, 710))
ink = (74, 38, 10)
text(n, "أتريد مني شيئا", 3, ink, None, 646, right=800)
text(n, "أيها الثرثار؟", 3, ink, None, 680, right=800)
pair(o.crop((350, 530, 980, 750)), n.crop((350, 530, 980, 750)), "08_qa/shots/proof_axel.png")

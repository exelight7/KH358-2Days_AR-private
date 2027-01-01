"""NFTR (DS bitmap font, 1bpp): read every glyph, render text. Run directly for a sheet."""
import struct
from PIL import Image, ImageDraw

def load(path):
    d = open(path, 'rb').read()
    f = d.find(b'FNIF'); g = d.find(b'PLGC'); h = d.find(b'HDWC')
    cw, ch, size, base, maxw, bpp = struct.unpack_from('<BBHBBB', d, g + 8)
    count = (struct.unpack_from('<I', d, g + 4)[0] - 16) // size
    first, last = struct.unpack_from('<HH', d, h + 8)
    widths = [struct.unpack_from('<bBB', d, h + 16 + 3 * i) for i in range(last - first + 1)]
    cmap = {}; k = d.find(b'PAMC')
    while k > 0:
        a, b, typ = struct.unpack_from('<HHH', d, k + 8); p = k + 20
        nxt = struct.unpack_from('<I', d, k + 16)[0]
        if typ == 0:
            s = struct.unpack_from('<H', d, p)[0]
            cmap.update({c: s + c - a for c in range(a, b + 1)})
        elif typ == 1:
            for c in range(a, b + 1):
                v = struct.unpack_from('<H', d, p + 2 * (c - a))[0]
                if v != 0xFFFF: cmap[c] = v
        else:
            for i in range(struct.unpack_from('<H', d, p)[0]):
                c, v = struct.unpack_from('<HH', d, p + 2 + 4 * i); cmap[c] = v
        k = nxt - 8 if nxt else 0
    glyphs = []
    for i in range(count):
        raw = d[g + 16 + i * size:g + 16 + (i + 1) * size]
        bits = ''.join(f'{x:08b}' for x in raw)
        glyphs.append([bits[r * cw:(r + 1) * cw] for r in range(ch)])
    return dict(cw=cw, ch=ch, base=base, finf=list(d[f:f + 40]), cmap=cmap,
                glyphs=glyphs, widths=widths)

def draw(font, text, color=(255, 255, 255), bg=(0, 0, 0), shadow=None):
    idx = [font['cmap'][ord(c)] for c in text]
    w = sum(font['widths'][i][2] for i in idx) + 2
    im = Image.new('RGB', (w, font['ch'] + 2), bg); x = 0
    for i in idx:
        left, _, adv = font['widths'][i]
        for passes in ([(1, 1, shadow)] if shadow else []) + [(0, 0, color)]:
            for y, row in enumerate(font['glyphs'][i]):
                for cx, bit in enumerate(row):
                    px = x + left + cx + passes[0]
                    if bit == '1' and 0 <= px < w: im.putpixel((px, y + passes[1]), passes[2])
        x += adv
    return im

if __name__ == '__main__':
    import sys
    font = load(sys.argv[1])
    lines = ["ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", "0123456789 .,!?'-:()/",
             "Something I can help you with there,", "Start a new game at this difficulty?"]
    ims = [draw(font, t) for t in lines]
    out = Image.new('RGB', (max(i.width for i in ims) + 4, sum(i.height + 2 for i in ims)), (0, 0, 0))
    y = 0
    for i in ims: out.paste(i, (2, y)); y += i.height + 2
    out.resize((out.width * 6, out.height * 6), Image.NEAREST).save(sys.argv[2])
    print({k: font[k] for k in ('cw', 'ch', 'base', 'finf')}, len(font['glyphs']))
    for c in "HxbgA.": i = font['cmap'][ord(c)]; print(c, font['widths'][i], font['glyphs'][i])

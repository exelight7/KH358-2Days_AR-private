"""Tile sheet <-> picture. A layout is a list of (x, y, w, h) sprites in tile order (1D OBJ mapping)."""
from PIL import Image

def _tiles(layout):
    for x, y, w, h in layout:
        for ty in range(h // 8):
            for tx in range(w // 8):
                yield x + tx * 8, y + ty * 8

def assemble(sheet, first, layout):
    out = Image.new("RGBA", (max(x + w for x, _, w, _ in layout), max(y + h for _, y, _, h in layout)))
    per = sheet.width // 8
    for n, pos in enumerate(_tiles(layout), first):
        sx, sy = n % per * 8, n // per * 8
        out.paste(sheet.crop((sx, sy, sx + 8, sy + 8)), pos)
    return out

def put_back(sheet, first, layout, picture):
    per = sheet.width // 8
    for n, (x, y) in enumerate(_tiles(layout), first):
        sheet.paste(picture.crop((x, y, x + 8, y + 8)), (n % per * 8, n // per * 8))

def cell_picture(sheet, objs):
    """objs from cells.banks (8bpp sheet: two tile units per tile)"""
    x0, y0 = min(o[0] for o in objs), min(o[1] for o in objs)
    out = Image.new("RGBA", (max(o[0] + o[2] for o in objs) - x0, max(o[1] + o[3] for o in objs) - y0))
    for x, y, w, h, tile, _, _ in objs:
        piece = assemble(sheet, tile // 2, [(0, 0, w, h)])
        out.alpha_composite(piece, (x - x0, y - y0))
    return out

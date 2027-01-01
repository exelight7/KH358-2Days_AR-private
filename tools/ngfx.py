"""Nitro 2D graphics inside a decompressed blob, edited in place at palette-index level (sizes never change)."""
import struct
import numpy as np
from PIL import Image
SIZES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)], 1: [(16, 8), (32, 8), (32, 16), (64, 32)],
         2: [(8, 16), (8, 32), (16, 32), (32, 64)]}

class Gfx:
    def __init__(self, blob, cells=None, screen=None, palette=None):
        self.b = b = bytearray(blob)
        i = b.find(b"RAHC") + 8
        self.rows, self.cols, bpp, self.mapping, self.linear, size, off = struct.unpack_from("<HHIIIII", b, i)
        self.bpp, self.at, self.size = (4, 8)[bpp == 4], i + off, size
        self.n = size // (8 * self.bpp)
        raw = np.frombuffer(bytes(b[self.at:self.at + size]), np.uint8)
        if self.bpp == 4:
            raw = np.stack([raw & 15, raw >> 4], 1).reshape(-1)
        self.tiles = raw.reshape(self.n, 8, 8).copy()
        if self.linear & 1:  # a plain bitmap, rows across the whole sheet
            w = self.cols * 8 if self.cols != 0xFFFF else 256
            self.tiles = raw.reshape(-1, 8, w // 8, 8).swapaxes(1, 2).reshape(-1, 8, 8).copy()
        self.pal = self._palette(palette or b)
        self.cells = self._cells(cells or b)
        self.screen = self._screen(screen or b)

    def _palette(self, b):
        i = b.find(b"TTLP")
        if i < 0:
            return np.array([[v * 17] * 3 for v in range(16)] * 16, np.uint8)
        size, off = struct.unpack_from("<II", b, i + 16)
        c = np.frombuffer(bytes(b[i + 8 + off:i + 8 + off + size]), "<u2")[:256]
        c = np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], 1) * 255 // 31
        return np.concatenate([c, np.zeros((256, 3), int)])[:256].astype(np.uint8)

    def _cells(self, b):
        i, cells = b.find(b"KBEC"), []
        if i < 0:
            return cells
        n, attr, off, self.shift = struct.unpack_from("<HHII", b, i + 8)
        base, step = i + 8 + off, 16 if attr & 1 else 8
        for c in range(n):
            count, _, oam = struct.unpack_from("<HHI", b, base + c * step)
            objs = []
            for k in range(count):
                a0, a1, a2 = struct.unpack_from("<HHH", b, base + n * step + oam + 6 * k)
                w, h = SIZES[a0 >> 14][a1 >> 14]
                x, y = a1 & 511, a0 & 255
                flip = (a1 >> 12) & 3 if not a0 & 256 else 0
                tile = (a2 & 1023) << (self.shift & 3)
                objs.append((x - 512 if x >= 256 else x, y - 256 if y >= 128 else y, w, h, tile // (self.bpp // 4), a2 >> 12, flip))
            cells.append(objs)
        return cells

    def _screen(self, b):
        i = b.find(b"NRCS")
        if i < 0:
            return None
        w, h, _, size = struct.unpack_from("<HHII", b, i + 8)
        return np.frombuffer(bytes(b[i + 20:i + 20 + size]), "<u2").reshape(h // 8, w // 8)

    def spots(self, objs):
        """(tile, x, y, palette, flip) of each 8x8 of a cell, back to front, from the cell's own corner"""
        x0, y0 = min(o[0] for o in objs), min(o[1] for o in objs)
        for x, y, w, h, t, pal, f in reversed(objs):
            for k in range(w * h // 64):
                tx, ty = k % (w // 8) * 8, k // (w // 8) * 8
                yield t + k, x - x0 + (w - 8 - tx if f & 1 else tx), y - y0 + (h - 8 - ty if f & 2 else ty), pal, f

    def screen_spots(self):
        for (r, c), v in np.ndenumerate(self.screen):
            yield int(v) & 1023, c * 8, r * 8, int(v) >> 12, int(v) >> 10 & 3

    def get(self, spots):
        """-> (colour index, palette bank), 0 = clear"""
        spots = list(spots)
        W, H = max(s[1] for s in spots) + 8, max(s[2] for s in spots) + 8
        idx, bank = np.zeros((H, W), np.uint8), np.zeros((H, W), np.uint8)
        for t, x, y, p, f in spots:
            if t < self.n:
                a = self.tiles[t][::-1 if f & 2 else 1, ::-1 if f & 1 else 1]
                m = a > 0
                idx[y:y + 8, x:x + 8][m] = a[m]
                bank[y:y + 8, x:x + 8][m] = p
        return idx, bank

    def put(self, spots, new):
        """write a changed picture back; only the tiles whose pixels changed"""
        spots = list(spots)
        old, _ = self.get(spots)
        done = {}
        for t, x, y, p, f in spots:
            if t < self.n and (old[y:y + 8, x:x + 8] != new[y:y + 8, x:x + 8]).any():
                a = new[y:y + 8, x:x + 8][::-1 if f & 2 else 1, ::-1 if f & 1 else 1]
                assert t not in done or (done[t] == a).all(), ("one tile, two pictures", t, x, y)
                done[t] = a.copy()
        for t, a in done.items():
            self.tiles[t] = a
        return set(done)

    def image(self, spots, bg=(0, 90, 120)):
        idx, bank = self.get(spots)
        rgb = self.pal[(bank.astype(int) * 16 * (self.bpp == 4) + idx) % 256]
        rgb = np.where((idx > 0)[..., None], rgb, np.array(bg, np.uint8))
        return Image.fromarray(rgb.astype(np.uint8))

    def data(self):
        t = self.tiles
        if self.linear & 1:
            w = self.cols * 8 if self.cols != 0xFFFF else 256
            t = t.reshape(-1, w // 8, 8, 8).swapaxes(1, 2)
        raw = t.reshape(-1)
        if self.bpp == 4:
            raw = raw[::2] | raw[1::2] << 4
        self.b[self.at:self.at + self.size] = raw.astype(np.uint8).tobytes()
        return bytes(self.b)

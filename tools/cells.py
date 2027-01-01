"""Read the cell (NCER) banks inside a .p2 archive: which sprites, from which tiles, make each picture."""
import importlib.util, struct, sys
s = importlib.util.spec_from_file_location("dd", "C:/Games/KH3582_AR/01_original/pristine/tools/decompress_data.py")
dd = importlib.util.module_from_spec(s); sys.modules["dd"] = dd; s.loader.exec_module(dd)
SIZES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)], 1: [(16, 8), (32, 8), (32, 16), (64, 32)],
         2: [(8, 16), (8, 32), (16, 32), (32, 64)]}

def blobs(path):
    d = open(path, "rb").read()
    yield d
    for off in range(0, len(d) - 8, 4):
        if d[off] in (0x10, 0x11) and 64 < int.from_bytes(d[off + 1:off + 4], "little") < 600000:
            try:
                yield dd.decompress_nitro(d[off:])[1]
            except Exception:
                pass

def banks(path):
    seen = set()
    for b in blobs(path):
        i = b.find(b"KBEC")
        while i >= 0:
            data = b[i:i + struct.unpack_from("<I", b, i + 4)[0]]
            if data not in seen and struct.unpack_from("<I", data, 12)[0] < len(data):
                seen.add(data)
                n, attr, off, mapping = struct.unpack_from("<HHII", data, 8)
                base, step = 8 + off, 16 if attr & 1 else 8
                cells = []
                for c in range(n):
                    count, _, oam = struct.unpack_from("<HHI", data, base + c * step)
                    objs = []
                    for k in range(count):
                        a0, a1, a2 = struct.unpack_from("<HHH", data, base + n * step + oam + 6 * k)
                        w, h = SIZES[a0 >> 14][a1 >> 14]
                        x, y = a1 & 511, a0 & 255
                        objs.append((x - 512 if x >= 256 else x, y - 256 if y >= 128 else y, w, h,
                                     (a2 & 1023) << (mapping & 3), a2 >> 12, (a1 >> 12) & 3))
                    cells.append(objs)
                yield cells
            i = b.find(b"KBEC", i + 4)

if __name__ == "__main__":
    for k, cells in enumerate(banks(sys.argv[1])):
        print("== bank", k, len(cells), "cells")
        for c, objs in enumerate(cells[:40]):
            print(c, objs[:12])

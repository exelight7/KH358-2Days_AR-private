"""Write the game's NFTR with the Arabic glyphs added. python tools/build_font.py <in.nftr> <out.nftr>"""
import struct, sys
import nftr, arfont

def rebuild(src, font):
    d = open(src, "rb").read()
    blocks, p = [], 16
    while p < len(d):
        n = struct.unpack_from("<I", d, p + 4)[0]
        blocks.append((d[p:p + 4], bytearray(d[p + 8:p + n])))
        p += n
    cw, ch = font["cw"], font["ch"]
    size = (cw * ch + 7) // 8
    for i, (tag, body) in enumerate(blocks):
        if tag == b"PLGC":
            head = struct.pack("<BBHBBBB", cw, ch, size, body[4], body[5], body[6], body[7])
            data = b"".join(int("".join(g).ljust(size * 8, "0"), 2).to_bytes(size, "big") for g in font["glyphs"])
            blocks[i] = (tag, bytearray(head + data))
        elif tag == b"HDWC":
            data = b"".join(struct.pack("<bBB", *w) for w in font["widths"])
            blocks[i] = (tag, bytearray(struct.pack("<HHI", 0, len(font["widths"]) - 1, 0) + data))
        elif tag == b"PAMC" and struct.unpack_from("<H", body, 4)[0] == 2:
            # the engine stops at the first block whose range holds the code, so merge into the scan block
            n = struct.unpack_from("<H", body, 12)[0]
            table = dict(struct.unpack_from("<HH", body, 14 + 4 * k) for k in range(n))
            table.update({c: g for c, g in font["cmap"].items() if c == 0x621 or c in arfont.build()})
            blocks[i] = (tag, bytearray(body[:12] + struct.pack("<H", len(table)) +
                                        b"".join(struct.pack("<HH", c, table[c]) for c in sorted(table))))
    out, where = bytearray(d[:16]), []
    for tag, body in blocks:
        body += b"\0" * (-len(body) % 4)
        where.append((tag, len(out) + 8))
        out += tag + struct.pack("<I", len(body) + 8) + body
    first = {}
    for tag, off in where:
        first.setdefault(tag, off)
    fin = first[b"FNIF"]
    struct.pack_into("<III", out, fin + 8, first[b"PLGC"], first[b"HDWC"], first[b"PAMC"])
    maps = [off for tag, off in where if tag == b"PAMC"]
    for a, b in zip(maps, maps[1:] + [0]):
        struct.pack_into("<I", out, a + 8, b)
    struct.pack_into("<I", out, 8, len(out))
    return bytes(out)

if __name__ == "__main__":
    src, dst = sys.argv[1:]
    orig = open(src, "rb").read()
    assert rebuild(src, nftr.load(src)) == orig, "roundtrip differs"
    font = arfont.extend(nftr.load(src))
    out = bytearray(rebuild(src, font))
    if dst.replace("\\", "/").endswith("font_eu_10.nftr"):  # dialogue boxes cut each line at its line feed, under the dots
        out[out.find(b"FNIF") + 9] = 12
    open(dst, "wb").write(out)
    back = nftr.load(dst)
    for c, g in font["cmap"].items():
        assert back["glyphs"][back["cmap"][c]] == font["glyphs"][g], hex(c)
    print("OK", dst, len(back["glyphs"]), "glyphs")

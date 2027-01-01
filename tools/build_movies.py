"""Movie subtitles into a game copy, as mod files. python tools/build_movies.py <game dir>
The DS movies carry no text: a mission script's _m section (mi/mi/<mission>), op/scr.z for the opening
and UI/sf/m.p2 for the ending name the movie (command 3.2) and draw each line at a frame (command 3.1,
one centred 256 px line of font_eu_10all, UTF-8). Only the English lines' operands change; the texts go
where the English ones were, or after the data. Written to mods/arabic/files/<path>, over the copy's file.
Table: 03_translation/movies_ar.tsv (<movie>:<line> <tab> Arabic)."""
import struct, sys
from pathlib import Path
import build_text, nftr, p2

ORIG = build_text.ORIG.parent / "nitrofs"
CLEAR, SHOW, PLAY, IF = "\x01", (3, 1), (3, 2), (0, 5)
STAGING = 0x8000  # the game loads one script entry into this many bytes

def commands(s):
    at, end = 4, struct.unpack_from("<I", s)[0]
    while at < end:
        words = struct.unpack_from("<H", s, at + 2)[0] & 0x7FF
        assert words, ("empty command", at)
        yield at, (s[at], s[at + 1]), s[at + 4:at + 4 * words]
        at += 4 * words

def text(s, v):
    at = struct.unpack_from("<I", s)[0] + v
    return s[at:s.index(b"\0", at)].decode("utf-8")

def english(s, all_english):
    """(movie, number of the line in it, operand's offset, text) of each English line"""
    pool, movie, until, count, out = struct.unpack_from("<I", s)[0], None, 0, {}, []
    for at, cmd, arg in commands(s):
        if cmd == PLAY:
            names = [text(s, v) for mode, v in struct.iter_unpack("<hxxi", arg) if mode == 2]
            movie = names[0][len("/mv/"):-len(".mods")]
        elif cmd == IF:
            v, jump = struct.unpack_from("<ii", arg)
            field, _, _, value = struct.unpack_from("<4i", s, pool + v + 4)
            if field == 0x20110000 and value == 1:  # the language is English, else jump
                until = 4 + jump
        elif cmd == SHOW and (all_english or at < until):
            line = text(s, struct.unpack_from("<i", arg, 4)[0])
            if line != CLEAR:
                out.append((movie, count.setdefault(movie, 0), at + 8, line))
                count[movie] += 1
    return out

def translate(s, all_english, table):
    lines = [(at, t, table[f"{movie}:{n}"]) for movie, n, at, t in english(s, all_english) if t]
    if not lines:
        return s
    pool, out = struct.unpack_from("<I", s)[0], bytearray(s)
    ours = {at for at, _, _ in lines}
    # a value of any other command may name a text too: such a text stays
    kept = {struct.unpack_from("<i", s, i)[0] for i in range(8, pool, 4) if i not in ours}
    free = []
    for v, t in sorted({(struct.unpack_from("<i", s, at)[0], t) for at, t, _ in lines}):
        end = v + (len(t.encode()) + 4 & ~3)
        if not any(v <= k < end for k in kept):
            free = free[:-1] + [[free[-1][0], end]] if free and free[-1][1] == v else free + [[v, end]]
    placed = {}
    for at, _, new in lines:
        if new not in placed:
            raw = new.encode("utf-8") + b"\0"
            raw += b"\0" * (-len(raw) % 4)
            hole = next((h for h in free if h[1] - h[0] >= len(raw)), None)
            if hole:
                placed[new] = hole[0]
                hole[0] += len(raw)
                out[pool + placed[new]:pool + placed[new] + len(raw)] = raw
            else:
                out += b"\0" * (-len(out) % 4)
                placed[new] = len(out) - pool
                out += raw
        struct.pack_into("<i", out, at, placed[new])
    for (at, _, new) in lines:
        assert text(out, struct.unpack_from("<i", out, at)[0]) == new
    return bytes(out)

def archive(e):
    """a CAKP script archive: [(name, table entry, offset, size)], in the data's order"""
    first, second = struct.unpack_from("<II", e, 8)
    if second == 0xFFFFFFFF:  # an archive of another kind
        return []
    names, count = struct.unpack_from("<I", e, first + 4)[0], struct.unpack_from("<I", e, second)[0]
    at = struct.unpack_from(f"<{count + 1}H", e, names)[1:]
    out = []
    for i in range(count):
        slot = second + 4 + 4 * i
        out.append((e[names + at[i]:e.index(b"\0", names + at[i])].decode(), slot, count,
                    *struct.unpack_from("<I", e, slot), *struct.unpack_from("<I", e, slot + 4 * count)))
    return sorted(out, key=lambda x: x[3])

def translate_archive(orig, base, table):
    """base with its movie sections made again from orig's"""
    source = {name: orig[a:a + n] for name, _, _, a, n in archive(orig)}
    blocks = archive(base)
    out = bytearray(base[:blocks[0][3]])
    for name, slot, count, a, n in blocks:
        data = base[a:a + n]
        if name == "_m" or name == "_m_en":
            data = translate(source[name], name == "_m_en", table)
        out += b"\0" * (-len(out) % 32)
        struct.pack_into("<I", out, slot, len(out))
        struct.pack_into("<I", out, slot + 4 * count, len(data))
        out += data
    return bytes(out + b"\0" * (-len(out) % 32))

def entries(b):
    n, data = struct.unpack_from("<H", b, 2)[0] & 0x1FF, struct.unpack_from("<I", b, 12)[0]
    offs, at = struct.unpack_from(f"<{n}H", b, 16), 16 + (n + 1) // 2 * 4
    sizes = struct.unpack_from(f"<{n}I", b, at)
    return data, at, [(b[data + o * 512:data + o * 512 + (s & 0x7FFFFFFF)], s >> 31) for o, s in zip(offs, sizes)]

def unpacked(raw, lz):
    return p2.dd.decompress_nitro(raw)[1] if lz and raw else raw

def packed(data, like):
    return like[:1] + build_text.lz11_store(data)[1:]  # literals alone read the same in LZ10 and LZ11

def translate_p2(orig, base, table):
    start, sizes_at, items = entries(base)
    out, changed = bytearray(base[:start]), 0
    for i, ((raw, lz), (oraw, olz)) in enumerate(zip(items, entries(orig)[2], strict=True)):
        source = unpacked(oraw, olz)
        new = None
        if any(english(s, whole) for s, whole in movie_scripts(source)):
            if source[:4] == b"CAKP":
                new = translate_archive(source, unpacked(raw, lz), table)
            else:
                new = translate(source, False, table)
            assert len(new) <= STAGING, ("too long for the game's buffer", i, len(new))
            raw, changed = packed(new, raw) if lz else new, changed + 1
            assert unpacked(raw, lz) == new
        out += b"\0" * (-len(out) % 512)
        struct.pack_into("<H", out, 16 + 2 * i, (len(out) - start) // 512)
        struct.pack_into("<I", out, sizes_at + 4 * i, len(raw) | lz << 31)
        out += raw
    return bytes(out + b"\0" * (-len(out) % 512)), changed

def movie_scripts(e):
    """(script, whether all of it is English) of an archive entry's movie scripts"""
    if e[:4] == b"CAKP":
        return [(e[a:a + n], name == "_m_en") for name, _, _, a, n in archive(e) if name in ("_m", "_m_en")]
    return [(e, False)] if b"/mv/843.mods" in e else []  # the ending's bare script

def source_lines():
    """{movie:line -> English} over every script; the same movie has the same lines everywhere"""
    found = {}
    def add(script, all_english):
        for movie, n, _, t in english(script, all_english):
            assert found.setdefault(f"{movie}:{n}", t) == t, (movie, n)
    for rel in files():
        b = (ORIG / rel).read_bytes()
        if rel == "op/scr.z":
            add(p2.dd.decompress_nitro(b)[1], False)
            continue
        for raw, lz in entries(b)[2]:
            for script, whole in movie_scripts(unpacked(raw, lz)):
                add(script, whole)
    return found

def files():
    missions = [f"mi/mi/{p.name}" for p in sorted((ORIG / "mi/mi").iterdir()) if p.name.isdigit()]
    return [m for m in missions if (ORIG / m).read_bytes()[:2] == b"P2"] + ["op/scr.z", "UI/sf/m.p2"]

def translations(font):
    source = source_lines()
    rows = [l.split("\t") for l in Path("03_translation/movies_ar.tsv").read_text(encoding="utf-8").split("\n") if l]
    assert {k for k, _ in rows} == {k for k, t in source.items() if t} and len(rows) == len(dict(rows)), "lines differ"
    table = dict(zip([k for k, _ in rows], build_text.shape([ar for _, ar in rows]), strict=True))
    for k, line in table.items():
        missing = {c for c in line if ord(c) not in font["cmap"]}
        assert not missing, (k, missing)
        wide = sum(font["widths"][font["cmap"][ord(c)]][2] for c in line)
        assert wide <= 256, ("wider than the screen", k, wide)
    return table

if __name__ == "__main__":
    game = Path(sys.argv[1])
    data, mod = game / "data/extracted/1ecf5e7a41a2ae48/nitrofs", game / "mods/arabic/files"
    table = translations(nftr.load(str(data / "text/font_eu_10all.nftr")))
    for rel in files():
        orig, target = (ORIG / rel).read_bytes(), mod / rel
        base = (target if target.exists() else data / rel).read_bytes()
        if rel == "op/scr.z":
            script = translate(p2.dd.decompress_nitro(orig)[1], False, table)
            assert len(script) <= STAGING
            new, changed = packed(script, orig), 1
        else:
            new, changed = translate_p2(orig, base, table)
        if changed:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(new)
            print(rel, changed, "scripts")
    print("movies:", len({k.split(':')[0] for k in table}), "movies,", len(table), "lines")

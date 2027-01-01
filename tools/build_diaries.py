"""Diaries, enemy profiles, day titles and the narration of the manual into a game copy. python tools/build_diaries.py <game dir>
rpt_en, enm_en: u32 count, then per entry [u16 id][u16 title, body, second page lengths, with the nul][u32 offsets of the
three], in UTF-16 units from the end of the entries. cal/ttl_en and mnl_en.s: the .s layout of build_text.py.
Tables in 03_translation: rpt_ar.tsv, enm_ar.tsv: <entry> <tab> title <tab> body [<tab> second page]; \\n starts a paragraph,
an empty one is a blank line, lines are broken here. ttl_ar.tsv, mnl_ar.tsv: <string> <tab> Arabic, \\n breaks a line.
--review also writes 08_qa/audit/diaries_review.csv."""
import csv, re, struct, sys
from pathlib import Path
import build_text, nftr, p2
from build_events import GAP

ORIG = build_text.ORIG.parent / "nitrofs"
LANGS = "en fr de it es".split()  # the game's own texts set every limit
WIDE, NARROW = 224, 144  # px; the first four lines stand beside a picture (not in the later diaries, by other hands)
ROOM = {"rpt": lambda n, page: [NARROW if page == 1 and n < 60 else WIDE] * 4 + [WIDE] * 5,
        "enm": lambda n, page: [NARROW] * 4 + [WIDE] * 5}
INDENT = 12

def parse(b):
    n = struct.unpack_from("<I", b)[0]
    base, out = 4 + 20 * n, []
    for i in range(n):
        ident, *lens, a, c, d = struct.unpack_from("<4H3I", b, 4 + 20 * i)
        out.append((ident, *(b[base + 2 * at:base + 2 * (at + k)].decode("utf-16le") for at, k in zip((a, c, d), lens))))
    return out

def build(entries):
    head, body, at = bytearray(struct.pack("<I", len(entries))), "", 0
    for ident, *parts in entries:
        offs = []
        for p in parts:
            offs.append(at)
            at += len(p)
        head += struct.pack("<4H3I", ident, *map(len, parts), *offs)
        body += "".join(parts)
    return bytes(head) + body.encode("utf-16le")

def parse_s(b):
    p, out = struct.unpack_from("<I", b)[0], []
    while p < len(b):
        n = struct.unpack_from("<I", b, p)[0]
        out.append(b[p + 4:p + n].decode("utf-16le"))
        p += n
    return out

def build_s(head, strings):
    out = bytearray(head)
    for s in strings:
        raw = s.encode("utf-16le")
        out += struct.pack("<I", len(raw) + 4) + raw
    return bytes(out)

def table(name):
    rows = [l.split("\t") for l in Path(f"03_translation/{name}_ar.tsv").read_text(encoding="utf-8").split("\n") if l]
    out = {int(r[0]): r[1:] for r in rows}
    assert len(out) == len(rows), ("an entry twice", name)
    return out

def wrap(text, room, wide):
    """[(line, right edge)]: as many words as fit; None if there are too many lines"""
    out = []
    for p in text.split("\\n"):
        words, first = p.split(" "), True
        while words:
            if len(out) == len(room):
                return None
            edge = room[len(out)] - (INDENT if first and p and not p.startswith("نصيحة:") else 0)
            line = [words.pop(0)]
            assert wide[line[0]] <= edge, ("a word is too wide", line)
            while words and sum(wide[w] + 3 for w in line) + wide[words[0]] <= edge:
                line.append(words.pop(0))
            out.append((" ".join(line), edge))
            first = False
    return out

def pad(visual, edge, px):  # drawn from the left: blanks before a line put it at the right
    gap = max(edge - px(visual), 0) if visual else 0
    return GAP * (gap // 10) + " " * (gap % 10 // 3) + visual

def checked(source, line, font):
    missing = {c for c in line if c != "\n" and ord(c) not in font["cmap"]}
    assert not missing, ("not in the font", source, missing)
    return line + "\0"

def write(game, rel, data):
    packed = build_text.lz11_store(data)
    assert p2.dd.decompress_nitro(packed)[1] == data
    root, mod = game / "data/extracted/1ecf5e7a41a2ae48", game / "mods/arabic/files" / rel
    (root / "nitrofs" / rel).write_bytes(packed)
    plain = root / "decompressed" / rel.removesuffix(".z")
    if plain.exists():
        plain.write_bytes(data)
    if mod.exists():  # it would hide the file in data
        mod.write_bytes(packed)

if __name__ == "__main__":
    game = Path(sys.argv[1])
    font = nftr.load(str(game / "data/extracted/1ecf5e7a41a2ae48/nitrofs/text/font_eu_10.nftr"))
    px = lambda s: sum(font["widths"][font["cmap"][ord(c)]][2] for c in s if ord(c) in font["cmap"])
    read = lambda rel: p2.dd.decompress_nitro((ORIG / rel).read_bytes())[1]
    files, review = {}, []
    for name in ("rpt", "enm"):
        rel = "UI/cm/str/%s_%s.z"
        orig = read(rel % (name, "en"))
        entries, ar = parse(orig), table(name)
        assert build(entries) == orig, ("unchanged rebuild differs", name)
        others = [parse(read(rel % (name, l))) for l in LANGS]
        title_px = max(px(e[1]) for o in others for e in o)
        longest = [max(len(e[k]) for o in others for e in o) for k in (2, 3)]
        assert ar.keys() == {i for i, e in enumerate(entries) if len(e[2]) > 1}, ("entries missing or empty", name)
        words = sorted({w for r in ar.values() for t in r[1:] for w in t.replace("\\n", " ").split(" ")})
        wide = dict(zip(words, map(px, build_text.shape(words)), strict=True))
        jobs, problems = [], []
        for i, (title, *pages) in ar.items():
            _, _, body, second = entries[i]
            assert len(pages) == 1 + (len(second) > 1), ("pages differ", name, i)
            lines = [wrap(t, ROOM[name](i, k), wide) for k, t in enumerate(pages, 1)]
            if None in lines:
                problems.append((name, i, "too many lines"))
            jobs.append((i, title, lines))
        assert not problems, problems
        shaped = iter(build_text.shape([t for _, title, pages in jobs for t in (title, *(l for p in pages for l, _ in p))]))
        for i, title, pages in jobs:
            shown = next(shaped)
            assert px(shown) <= title_px, ("title too wide", name, i)
            ident, english, *old = entries[i]
            texts = [checked(i, "\n".join(pad(next(shaped), edge, px) for _, edge in p), font) for p in pages]
            for t, most in zip(texts, longest):
                assert len(t) <= most, ("more characters than the game has", name, i, len(t), most)
                assert all(px(l) <= WIDE for l in t[:-1].split("\n"))
            entries[i] = (ident, checked(i, shown, font), *texts, *old[len(texts):])
            review.append((f"{name}:{i}", "title", english[:-1], title))
            review += [(f"{name}:{i}", f"page {k}", o[:-1], "\n".join(l for l, _ in p)) for k, (o, p) in enumerate(zip(old, pages), 1)]
        new = build(entries)
        assert parse(new) == entries and len(new) <= max(len(read(rel % (name, l))) for l in LANGS), ("too big", name)
        files[rel % (name, "en")] = new
    for name, rel in (("ttl", "UI/cal/ttl_%s.z"), ("mnl", "UI/mnl/mnl_%s.s.z")):
        orig, ar = read(rel % "en"), table(name)
        strings = parse_s(orig)
        head = orig[:struct.unpack_from("<I", orig)[0]]
        assert build_s(head, strings) == orig, ("unchanged rebuild differs", name)
        assert ar.keys() == set(range(len(strings))), ("strings missing", name)
        others = [parse_s(read(rel % l)) for l in LANGS]
        room = max(px(l) for o in others for s in o for l in s.split("\n"))
        rows = [r[0].split("\\n") for _, r in sorted(ar.items())]
        shaped = iter(build_text.shape([l for r in rows for l in r]))
        new = []
        for i, r in enumerate(rows):
            lines = [next(shaped) for _ in r]
            most = max(o[i].count("\n") + 1 for o in others)
            edge = max(map(px, lines))
            assert edge <= room and len(r) <= most, ("does not fit", name, i, edge, room, len(r), most)
            new.append(checked(i, "\n".join(pad(l, edge, px) if len(r) > 1 else l for l in lines), font))
            review.append((f"{name}:{i}", "", strings[i].rstrip("\0"), "\n".join(r)))
        files[rel % "en"] = build_s(head, new)
        assert parse_s(files[rel % "en"]) == new
    for rel, data in files.items():
        write(game, rel, data)
    if "--review" in sys.argv:
        with open("08_qa/audit/diaries_review.csv", "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([("index", "part", "english", "arabic"), *review])
    print("diaries:", {k: len(v) for k, v in files.items()}, len(review), "texts")

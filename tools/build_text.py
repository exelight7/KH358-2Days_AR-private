"""Build every translated .s file into a game copy. python tools/build_text.py <game dir>
Table: 03_translation/ui_ar.tsv (index into 02_extracted/unique.json <tab> Arabic; literal \\n; {h}..{/h} highlight)."""
import json, re, struct, subprocess, sys
from pathlib import Path
import arfont, p2, ttr, nftr

SRC = Path("01_original/0.1.5/data/extracted/1ecf5e7a41a2ae48")
ORIG = Path("C:/Games/KH3582_AR/01_original/pristine/1ecf5e7a41a2ae48/decompressed")
FONT = arfont.extend(nftr.load(str(SRC / "nitrofs/text/font_eu_10.nftr")))
ICONS = "[\u3300-\u33ff]+"  # button pictures, several parts that must keep their order
PRINTF = r"%(?:d|s|%)"

def shape(lines):
    Path("06_build/shape.in").write_text("\n".join(lines), encoding="utf-8")
    hidden = Path("06_build/shape.in")
    hidden.write_text(hidden.read_text(encoding="utf-8").replace("%d%%", "\ue000"), encoding="utf-8")  # or the shaper flips it
    subprocess.run([sys.executable, "tools/vendor/game-arabization/ar_shape.py", "--mode", "visual", "--harakat",
                    "strip", "--tag", ICONS, "-i", "06_build/shape.in", "-o", "06_build/shape.out"], check=True)
    return Path("06_build/shape.out").read_text(encoding="utf-8").replace("\ue000", "%d%%").rstrip("\n").split("\n")

def px(s):
    return sum(FONT["widths"][FONT["cmap"][ord(c)]][2] for c in s if ord(c) in FONT["cmap"])

def translations(source_list="02_extracted/unique.json", tsv="03_translation/ui_ar.tsv"):
    src = json.loads(Path(source_list).read_text(encoding="utf-8"))
    rows = [l.split("\t", 1) for l in Path(tsv).read_text(encoding="utf-8").split("\n") if l]
    lines, spans = [], []
    for i, ar in rows:
        parts, marks, lit = ar.split("\\n"), [], False
        for p in parts:  # a highlight may run over two lines: mark each line's own part
            if "{h}" in p: lit = True
            inner = None
            if lit:
                inner = p.split("{h}")[-1].split("{/h}")[0]
            if "{/h}" in p: lit = False
            marks.append(inner)
        spans.append((src[int(i)], len(lines), len(parts), marks))
        lines += [p.replace("{h}", "").replace("{/h}", "") for p in parts]
    done = shape(lines)
    assert len(done) == len(lines), "shaper changed the line count"
    hl = [m for _, _, _, ms in spans for m in ms]
    needed = [(k, m) for k, m in enumerate(hl) if m]
    for (k, m), vis in zip(needed, shape([m for _, m in needed])):
        assert vis in done[k], ("highlight lost", m)
        done[k] = done[k].replace(vis, "\x02" + vis + "\x01")
    table = {}
    # strings the game stacks in one box: the difficulty descriptions and the warning under them
    box = [sp for sp in spans if sp[0].startswith(("An easy mode", "The normal diff", "A thrilling", "You can't change modes"))]
    assert len(box) in (0, 4)
    box_wide = max((px(l) for _, a, n, _ in box for l in done[a:a + n]), default=0)
    for sp in spans:
        source, a, n, _ = sp
        out = done[a:a + n]
        wide = box_wide if sp in box else max(map(px, out))
        out = [" " * round((wide - px(l)) / px(" ")) + l for l in out]  # multi-line text is drawn from the left
        target = "\n".join(out)
        assert re.findall(PRINTF, source) == re.findall(PRINTF, target), (source, target)
        missing = {c for c in target if c not in "\n\x01\x02" and c not in source and ord(c) not in FONT["cmap"]}
        missing = {c for c in missing if not "\u3300" <= c <= "\u33ff"}
        assert not missing, (source, missing)
        table[source] = target
    return table

def build_db(data):
    """item and panel descriptions: a P2 archive of string tables (member 20 is internal Japanese)"""
    table = translations("02_extracted/db_unique.json", "03_translation/db_ar.tsv")
    orig = (ORIG.parent / "nitrofs/db/db_en.p2").read_bytes()
    members = [m if i == 20 else p2.build([table.get(t, t) for t in p2.texts(m)]) for i, m in enumerate(p2.unpack(orig))]
    (data / "nitrofs/db/db_en.p2").write_bytes(p2.pack(orig, members))
    print("db:", len(table), "translations")

def build_ttr(data):
    """tutorial pop-ups"""
    table = translations("02_extracted/ttr_unique.json", "03_translation/ttr_ar.tsv")
    orig = p2.dd.decompress_nitro((ORIG.parent / "nitrofs/UI/btlttr/ttr_en.dat.z").read_bytes())[1]
    new = ttr.build(ttr.parse(orig), table)
    (data / "nitrofs/UI/btlttr/ttr_en.dat.z").write_bytes(lz11_store(new))
    plain = data / "decompressed/UI/btlttr/ttr_en.dat"
    if plain.exists():
        plain.write_bytes(new)
    print("tutorials:", len(table), "translations")

def lz11_store(data):  # literals only: valid LZ11, no compression
    out = bytearray(b"\x11" + len(data).to_bytes(3, "little"))
    for i in range(0, len(data), 8):
        out += b"\0" + data[i:i + 8]
    return bytes(out)

if __name__ == "__main__":
    data = Path(sys.argv[1]) / "data/extracted/1ecf5e7a41a2ae48"
    build_db(data)
    build_ttr(data)
    table, total = translations(), 0
    for rel in json.loads(Path("02_extracted/s_strings.json").read_text(encoding="utf-8")):
        orig = (ORIG / rel).read_bytes()
        head = struct.unpack_from("<I", orig)[0]
        out, p, used = bytearray(orig[:head]), head, 0
        while p + 4 <= len(orig) and 4 <= (n := struct.unpack_from("<I", orig, p)[0]) <= len(orig) - p:
            s = orig[p + 4:p + n].decode("utf-16le").rstrip("\0")
            used += s in table
            raw = (table.get(s, s) + "\0").encode("utf-16le")
            out += struct.pack("<I", len(raw) + 4) + raw
            p += n
        out += orig[p:]
        if used:
            (data / "decompressed" / rel).write_bytes(out)
            packed = data / "nitrofs" / (rel + ".z")  # some files are stored uncompressed
            if packed.exists():
                packed.write_bytes(lz11_store(bytes(out)))
            else:
                assert (data / "nitrofs" / rel).exists(), rel
                (data / "nitrofs" / rel).write_bytes(out)
            total += used
    print("OK", len(table), "translations,", total, "strings written")

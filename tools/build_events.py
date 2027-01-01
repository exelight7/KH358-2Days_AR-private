"""Scene and mission dialogue into a game copy, as mod files. python tools/build_events.py <game dir>
A line is a step's mode-0x40 operand: seven words in the script's data, the offsets of the Japanese, English,
French, German, Italian and Spanish texts (UTF-8) and -1. Scenes are bare scripts in ev/EV_*.p2; missions
(mi/mi/<number>) hold script archives, whose movie sections belong to build_movies.py: each of the two scripts
keeps the other's sections, so they run in any order.
Tables: 03_translation/ev_ar.tsv (scenes), mi_ar.tsv (missions): <unit> <tab> Arabic, a unit being a text with its
speaker, numbered in the order units() finds them. Lines are broken here; \\n forces a break. A mission text that opens
with its speaker's name in capitals is translated without it. --review also writes 08_qa/audit/events_review.csv."""
import csv, json, re, struct, sys
from pathlib import Path
import build_movies as bm, build_text, nftr

SCENES = ["EV_S", "EV_TT", "EV_AL", "EV_BB", "EV_HE", "EV_AW", "EV_NM", "EV_PP"]
SPEAK, FACE, MESSAGE, CHOICE, SCORES, TICKER = (1, 29), (1, 32), (2, 63), (2, 64), (7, 1), (19, 0)
NAMES = dict(zip("ROXAS AXEL XION SAÏX XIGBAR XALDIN VEXEN LEXAEUS ZEXION DEMYX LUXORD MARLUXIA LARXENE MOOGLE "
                 "HAYNER PENCE OLETTE VOICE".split(),
                 "روكسس أكسل شيون سايكس زيغبار خالدين فيكسن ليكسيوس زيكسيون ديمكس لوكسورد مارلوكسيا لاركسين موغل "
                 "هاينر بينس أوليت صوت".split()),
             **{"PLAYING CARD": "ورقة لعب", "BULLETIN BOARD": "لوحة الإعلانات", "NO. ⅩⅣ": "الرقم 14"})
# the portraits (command 1.32): each one's character in UI/btl/en/chara.s (data_ov002_0207deb8)
FACES = [int(x) for x in """0 0 0 0 0 0 1 1 1 1 1 1 1 1 2 3 3 3 3 4 4 4 5 5 6 7 7 7 7 7 8 9 9 9 10 10 11 11 12 13 13 13 14 14 14 14 15 15 15 16 16
17 17 17 17 17 18 18 18 18 19 19 19 19 20 20 20 20 21 21 21 21 22 22 22 22 23 23 23 24 24 24 25 25 25 26 27 28 28 28
28 29 29 29 30 30 30 30 31 31 31 31 31 31 32 33 33 33 33 33 34 34 34 35 35 35 35 36 36 36 36 36 37 37 37 37 37 38 38
39 39 8 8 8 8 8 8 8 8 8 8 8 40 40 40 40 41 42 42 42 43 43 43 44 45 46 46 46 47 47 47 48 48 48 49 49 49 50 50 50 50 50
50 50 50 50 51 51 51""".split()]
CHARA = json.loads(Path("02_extracted/s_strings.json").read_text(encoding="utf-8"))["UI/btl/en/chara.s"]
GAP = "\u00a0"  # a blank 10 px wide: fewer characters for the game to type out than spaces

def operands(s):
    """(command, number of the operand, its table's offset, portrait) of each line of a script"""
    face = -1
    for at, cmd, arg in bm.commands(s):
        slots = [(k, *x) for k, x in enumerate(struct.iter_unpack("<hhi", arg[:len(arg) // 8 * 8]))]
        if cmd == FACE:
            face = slots[0][3]
        if cmd[0]:  # group 0 has commands whose words are no operands
            for k, mode, _, v in slots:
                if mode == 0x40:
                    yield cmd, k, v, face if cmd == SPEAK else -1

def words(s, v):
    return struct.unpack_from("<7i", s, struct.unpack_from("<I", s)[0] + v)

def lines(s):
    """(command, operand, table, English, speaker) of each line worth translating"""
    for cmd, k, v, face in operands(s):
        w = words(s, v)
        if w[6] == -1 and w[1] >= 0 and re.search("[A-Za-z]", t := bm.text(s, w[1])):
            yield cmd, k, v, t, CHARA[FACES[face]] if face >= 0 else ""

def missions():
    return [f for f in bm.files() if f.startswith("mi/")]

def scripts(rel):
    for i, (raw, lz) in enumerate(bm.entries((bm.ORIG / rel).read_bytes())[2]):
        e = bm.unpacked(raw, lz)
        if rel.startswith("ev/"):
            if e: yield i, "", e
        elif e[:4] == b"CAKP":
            for name, _, _, a, n in bm.archive(e):
                yield i, name, e[a:a + n]

def units():
    """[[area, speaker, English], [(file, entry, script, command, operand)]]: the same text of the same speaker once"""
    found = {}
    for rel in [f"ev/{n}.p2" for n in SCENES] + missions():
        for i, name, s in scripts(rel):
            for cmd, k, _, t, who in lines(s):
                found.setdefault((rel[:2], who, t), []).append((rel, i, name, cmd, k))
    return [(key, uses) for key, uses in found.items()]

def rewrite(s, area, table, squeeze):
    """the script with its English lines' texts changed: in the old texts' places, the rest after the data.
    squeeze: the other languages' texts give their room too, and show the Arabic"""
    todo = {}
    for _, _, v, t, who in lines(s):
        new = table.get((area, who, t), t).encode("utf-8")
        assert todo.setdefault(v, (words(s, v)[1], new))[1] == new, ("one text, two speakers", t)
    pool = struct.unpack_from("<I", s)[0]
    ours = lambda v: [k for k, o in enumerate(words(s, v)[:6]) if v in todo and o >= 0 and (k == 1 or squeeze)]
    tables = {v for _, _, v, _ in operands(s)}
    kept = {struct.unpack_from("<i", s, i)[0] for i in range(4, pool, 4)}
    kept |= {o for v in tables for k, o in enumerate(words(s, v)[:6]) if k not in ours(v)}
    out, free, placed = bytearray(s), [], {}
    for o in sorted({words(s, v)[k] for v in todo for k in ours(v)}):
        raw = bm.text(s, o).encode("utf-8")
        end = o + (len(raw) + 4 & ~3)
        if o % 4 or pool + end > len(s) or any(s[pool + o + len(raw):pool + end]) or any(o <= u < end for u in kept):
            placed[raw] = o  # stays
        elif free and free[-1][1] == o:
            free[-1][1] = end
        else:
            free.append([o, end])
    for a, b in free:
        out[pool + a:pool + b] = bytes(b - a)
    for v, (_, new) in sorted(todo.items(), key=lambda x: x[1][0]):
        if new not in placed:
            raw = new + b"\0" * (4 - len(new) % 4)
            hole = next((h for h in free if h[1] - h[0] >= len(raw)), None)
            if hole:
                placed[new], hole[0] = hole[0], hole[0] + len(raw)
                out[pool + placed[new]:pool + placed[new] + len(raw)] = raw
            else:
                out += b"\0" * (-(len(out) - pool) % 4)
                placed[new] = len(out) - pool
                out += raw
        for k in ours(v):
            struct.pack_into("<i", out, pool + v + 4 * k, placed[new])
    for v in tables:  # every text is as it was or as asked
        for k, (o, was) in enumerate(zip(words(out, v)[:6], words(s, v)[:6])):
            assert o < 0 or bm.text(out, o).encode("utf-8") == (todo[v][1] if k in ours(v) else bm.text(s, was).encode("utf-8"))
    return bytes(out)

def rewrite_archive(orig, base, table, squeeze):
    """the archive of orig rewritten, with base's movie sections"""
    ours, blocks = {n: orig[a:a + k] for n, _, _, a, k in bm.archive(orig)}, bm.archive(base)
    out = bytearray(base[:blocks[0][3]])
    for name, slot, count, a, n in blocks:
        data = base[a:a + n] if name in ("_m", "_m_en") else rewrite(ours[name], "mi", table, squeeze)
        out += b"\0" * (-len(out) % 32)
        struct.pack_into("<I", out, slot, len(out))
        struct.pack_into("<I", out, slot + 4 * count, len(data))
        out += data
    return bytes(out + b"\0" * (-len(out) % 32))

def rewrite_p2(rel, orig, base, table):
    start, sizes_at, items = bm.entries(base)
    out = bytearray(base[:start])
    for i, ((raw, lz), (oraw, olz)) in enumerate(zip(items, bm.entries(orig)[2], strict=True)):
        e, now = bm.unpacked(oraw, olz), bm.unpacked(raw, lz)
        room = (2 if len(e) > bm.STAGING else 1) * bm.STAGING  # a scene has 64 KB, a scene played as the second one 32
        new = now
        for squeeze in (False, True):
            if rel.startswith("ev/") and e:
                new = rewrite(e, "ev", table, squeeze)
            elif e[:4] == b"CAKP" and bm.archive(e):
                new = rewrite_archive(e, now, table, squeeze)
            if len(new) <= room:
                break
        assert len(new) <= room, ("too long for the game's buffer", rel, i, len(new))
        if new != now:
            raw = bm.packed(new, raw) if lz else new
            assert bm.unpacked(raw, lz) == new
        out += b"\0" * (-len(out) % 512)
        struct.pack_into("<H", out, 16 + 2 * i, (len(out) - start) // 512)
        struct.pack_into("<I", out, sizes_at + 4 * i, len(raw) | lz << 31)
        out += raw
    return bytes(out + b"\0" * (-len(out) % 512))

def split(parts, room, rows, wide):
    """the words of each forced line broken into as few lines as fit, as even as they go"""
    def fill(limit):
        out = []
        for p in parts:
            line, at = [], 0
            for w in p.split(" "):
                if line and at + 3 + wide[w] > limit:
                    out.append(" ".join(line))
                    line, at = [], 0
                at += wide[w] + 3 * bool(line)
                line.append(w)
            out.append(" ".join(line))
        return out
    best = fill(room)
    return next(l for limit in range(1, room + 1) if len(l := fill(limit)) == len(best) and
                all(sum(wide[w] + 3 for w in x.split(" ")) - 3 <= room for x in l)), len(best) <= rows

def translations(font):
    found = units()
    rows = {}
    for name in ("ev", "mi"):
        for l in Path(f"03_translation/{name}_ar.tsv").read_text(encoding="utf-8").split("\n"):
            if l:
                n, ar = l.split("\t")
                assert found[int(n)][0][0] == name and int(n) not in rows, ("wrong unit", l)
                rows[int(n)] = ar
    assert len(rows) == len(found), ("not translated", sorted(set(range(len(found))) - rows.keys())[:20])
    px = lambda t: sum(font["widths"][font["cmap"][ord(c)]][2] for c in t)
    # the room of a text drawn elsewhere: as wide as the widest of the game's own five languages at that operand
    room = {}
    for rel in missions():
        for _, _, s in scripts(rel):
            for cmd, k, v, _ in operands(s):
                if words(s, v)[6] == -1:
                    for o in words(s, v)[1:6]:
                        t = bm.text(s, o) if o >= 0 else ""
                        room[cmd, k] = max(room.get((cmd, k), 0), *(px([c for c in l if ord(c) in font["cmap"]]) for l in t.split("\n")))
    jobs, vocabulary = [], set()
    for n, ((area, who, en), uses) in enumerate(found):
        head, parts = en.split("\n")[0].strip(), rows[n].split("\\n") if rows[n] else []
        if area == "mi" and head in NAMES:
            parts = [NAMES[head], *parts]
        jobs.append((n, area, who, en, uses, parts))
        vocabulary |= {w for p in parts for w in p.split(" ")}
    vocabulary = sorted(vocabulary)
    wide = dict(zip(vocabulary, map(px, build_text.shape(vocabulary)), strict=True))
    problems, broken = [], []
    for n, area, who, en, uses, parts in jobs:
        cmd = uses[0][3]
        wide_enough = {SPEAK: 176 if who else 236,  # 188 runs under the portrait
                        MESSAGE: 236}.get(cmd) or \
            (236 if cmd == CHOICE and uses[0][4] == 0 else 190 if cmd == CHOICE else min(room[u[3], u[4]] for u in uses))
        most = 4 if cmd in (MESSAGE, SCORES) else 3 if cmd in (SPEAK, CHOICE) and uses[0][4] == 0 else 1
        if max(wide[w] for p in parts for w in p.split(" ")) > wide_enough:
            problems.append((n, "a word is too wide")); wide_enough = 999
        out, fits = split(parts, wide_enough, most, wide)
        if not fits:
            problems.append((n, f"{len(out)} lines of at most {most}, {wide_enough} px"))
        broken.append((n, area, who, en, cmd, uses, wide_enough, out))
    shaped = build_text.shape([l for b in broken for l in b[-1]])
    table, at, logical = {}, 0, {}
    for n, area, who, en, cmd, uses, right, out in broken:
        new, at = shaped[at:at + len(out)], at + len(out)
        logical[n] = "\n".join(out)
        def aligned(edge):  # drawn from the left: blanks before a line put it at the right
            gaps = [max(edge - px(l), 0) for l in new]
            return "\n".join(GAP * (g // 10) + " " * (g % 10 // 3) + l for g, l in zip(gaps, new))
        if en.startswith(" "):  # the game writes the points before the first line
            line = " " + "\n".join(new)
        elif cmd in (SPEAK, MESSAGE) or cmd == CHOICE and uses[0][4] == 0:
            edges = (right, *range(max(map(px, new)), 0, -10), 0)  # as far to the right as the game's 256 bytes let it
            line = next((l for edge in edges if len((l := aligned(edge)).encode("utf-8")) <= 255), "") or aligned(0)
        else:
            line = aligned(max(map(px, new))) if len(new) > 1 else new[0]
        if cmd in (SPEAK, MESSAGE) and len(line.encode("utf-8")) > 255:  # the game copies it into 256 bytes
            problems.append((n, f"{len(line.encode('utf-8'))} bytes of 255"))
        if len(line) > (127 if cmd == TICKER else 255):
            problems.append((n, "too many characters"))
        missing = {c for c in line if c != "\n" and ord(c) not in font["cmap"] and not "\u3300" <= c <= "\u33ff"}
        if missing:
            problems.append((n, f"not in the font: {missing}"))
        if sorted(re.findall(build_text.PRINTF, en)) != sorted(re.findall(build_text.PRINTF, line)):
            problems.append((n, "the %d differs"))
        table[area, who, en] = line
    for p in problems:
        print("PROBLEM", *p)
    assert not problems, f"{len(problems)} problems"
    return found, table, logical

def review(found, logical):
    with open("08_qa/audit/events_review.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["index", "speaker", "english", "arabic", "note"])
        for n, ((_, who, en), uses) in enumerate(found):
            first = en.split("\n")[0].strip()
            where = f"{uses[0][0]}#{uses[0][1]}{' ' + uses[0][2] if uses[0][2] else ''}" + (f", x{len(uses)}" if len(uses) > 1 else "")
            kind = {CHOICE: ", choice"}.get(uses[0][3], "")
            w.writerow([n, who or (first if first in NAMES else ""), en, logical[n], where + kind])

if __name__ == "__main__":
    game = Path(sys.argv[1])
    data, mod = game / "data/extracted/1ecf5e7a41a2ae48/nitrofs", game / "mods/arabic/files"
    rels = [f"ev/{n}.p2" for n in SCENES] + missions()
    for rel in rels:  # the texts written back as they were give the same file
        orig = (bm.ORIG / rel).read_bytes()
        assert rewrite_p2(rel, orig, orig, {}) == orig, ("unchanged rebuild differs", rel)
    found, table, logical = translations(nftr.load(str(data / "text/font_eu_10.nftr")))
    if "--review" in sys.argv:
        review(found, logical)
    for rel in rels:
        target = mod / rel
        base = (target if target.exists() else data / rel).read_bytes()
        new = rewrite_p2(rel, (bm.ORIG / rel).read_bytes(), base, table)
        if new != base:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(new)
    print("events:", len(rels), "files,", len(found), "texts,", sum(len(u) for _, u in found), "lines")

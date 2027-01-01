"""List every English .s string file of the game: path, strings, chars; writes 02_extracted/s_strings.json"""
import json, re, struct, collections
from pathlib import Path
ROOT = Path("C:/Games/KH3582_AR/01_original/pristine/1ecf5e7a41a2ae48/decompressed")

def read_s(b):
    head, count = struct.unpack_from("<II", b)
    p, out = head, []
    while p + 4 <= len(b) and (n := struct.unpack_from("<I", b, p)[0]) >= 4 and p + n <= len(b):
        out.append(b[p + 4:p + n].decode("utf-16le").rstrip("\0"))
        p += n
    return head, out, len(b) - p

files, codes, other = {}, collections.Counter(), []
for f in ROOT.rglob("*"):
    rel = f.relative_to(ROOT).as_posix()
    if not f.is_file() or not re.search(r"(_en\b|/en/)", rel):
        continue
    b = f.read_bytes()
    try:
        head, out, rest = read_s(b)
        assert f.suffix == ".s" and head == 8 and out
        files[rel] = out
        for s in out:
            codes.update(re.findall(r"[^\x20-\x7e\n]|[\\%<>{}\[\]#$]", s))
    except Exception:
        other.append((rel, len(b)))
Path("02_extracted/s_strings.json").write_text(json.dumps(files, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in sorted(files.items()):
    print(k, len(v), sum(map(len, v)))
u = {s for v in files.values() for s in v if re.search("[A-Za-z]", s)}
print("UNIQUE", len(u), sum(map(len, u)))
print("CODES", [(hex(ord(c)), c, n) for c, n in codes.most_common(30)])
print("NOT .s:", other[:40], len(other))

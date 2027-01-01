"""Apply review fixes to the translation tables: python tools/apply_fixes.py [--dry] <fixes.tsv>...
A fix: <table> <tab> <id> <tab> old fragment (empty: the whole text of a one-column row) <tab> new fragment."""
import sys
from pathlib import Path

dry, files = "--dry" in sys.argv, [a for a in sys.argv[1:] if a != "--dry"]
tables, bad, n = {}, 0, 0
for f in files:
    for i, l in enumerate(Path(f).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not l.strip() or l.startswith("#"):
            continue
        p = l.split("\t")
        path = Path(f"03_translation/{p[0]}.tsv")
        if len(p) != 4 or not path.exists():
            print("BAD LINE", f, i, l[:80]); bad += 1; continue
        if path not in tables:
            tables[path] = path.read_text(encoding="utf-8").split("\n")
        rows = tables[path]
        at = [k for k, r in enumerate(rows) if r.split("\t")[0] == p[1]]
        body = rows[at[0]].split("\t", 1)[1] if len(at) == 1 else None
        if body is None or (body.count(p[2]) != 1 if p[2] else "\t" in body):
            print("NO SINGLE MATCH", f, i, p[1], p[2][:60]); bad += 1; continue
        rows[at[0]] = p[1] + "\t" + (body.replace(p[2], p[3]) if p[2] else p[3])
        n += 1
print(n, "fixes good,", bad, "bad")
if bad:
    sys.exit(1)
if not dry:
    for path, rows in tables.items():
        path.write_text("\n".join(rows), encoding="utf-8", newline="\n")

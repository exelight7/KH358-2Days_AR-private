"""Hand the game that tools/install.py made Arabic over to the app, so its remove button gives back the original files.
python tools/adopt_app.py <game dir>    only adds the folder arabic-app; no game file changes"""
import filecmp, hashlib, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
game, kept = Path(sys.argv[1]), ROOT / "01_original/installed_backup"
state, ini = game / "arabic-app", "saves/settings.ini"
assert (game / "khdays-native.exe").exists() and not state.exists()
changed = [r for r in json.loads((kept / "files.json").read_text(encoding="utf-8"))["changed"] if r != ini]
files = [l.split("\t") for l in (ROOT / "app/payload/manifest.tsv").read_text(encoding="utf-8").splitlines()[1:]]
for sha, rel in files:  # the game must hold exactly what the app would put there
    assert hashlib.sha256((game / rel).read_bytes()).hexdigest() == sha, rel
assert set(changed) <= {rel for _, rel in files}
for rel in changed:
    (state / "backup" / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(kept / "files" / rel, state / "backup" / rel)
    assert filecmp.cmp(kept / "files" / rel, state / "backup" / rel, shallow=False)
old = (kept / "files" / ini).read_text(encoding="utf-8")
lines = ["V\t1\t0.1.5", *(f"F\t{rel}\t{sha}" for sha, rel in files), *(f"B\t{rel}" for rel in changed)]
for key in ("language", "native_code"):
    m = re.search(rf"(?m)^{key} *= *(.*?) *$", old)
    lines.append(f"S\t{key}\t=\t{m[1]}" if m else f"S\t{key}\t-")
(state / "receipt.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print("adopted:", len(files), "files,", len(changed), "originals kept")

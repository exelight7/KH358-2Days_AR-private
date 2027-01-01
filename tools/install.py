"""Install the Arabic files on the player's game, or take them off again.
python tools/install.py <game dir>          back up, copy, check
python tools/install.py <game dir> --undo   the game as it was (saves are never touched)"""
import filecmp, json, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "06_build/testgame"
game = Path(sys.argv[1])
backup = ROOT / "01_original/installed_backup"
listing = backup / "files.json"
assert (game / "khdays-native.exe").exists() and game.resolve() != TEST.resolve()
assert "khdays-native" not in subprocess.run(["tasklist"], capture_output=True, text=True).stdout, "close the game first"

def undo():
    old = json.loads(listing.read_text(encoding="utf-8"))
    for rel in old["changed"]:
        shutil.copy2(backup / "files" / rel, game / rel)
        assert filecmp.cmp(backup / "files" / rel, game / rel, shallow=False), rel
    for rel in old["new"]:
        (game / rel).unlink(missing_ok=True)
        for d in (game / rel).parents:
            if d == game / "mods" or d == game or any(d.iterdir()):
                break
            d.rmdir()
    print("restored", len(old["changed"]), "files, removed", len(old["new"]))

def install():
    old = json.loads(listing.read_text(encoding="utf-8")) if listing.exists() else {"changed": [], "new": []}
    todo = []
    for top in ("data/extracted", "mods"):
        for f in (TEST / top).rglob("*"):
            rel = f.relative_to(TEST).as_posix()
            if f.is_file() and not ((game / rel).exists() and filecmp.cmp(f, game / rel, shallow=False)):
                todo.append(rel)
    ini = "saves/settings.ini"
    for rel in [*todo, ini]:  # the backup of a file is the one before the first install
        if rel not in old["changed"] and rel not in old["new"]:
            if (game / rel).exists():
                (backup / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(game / rel, backup / "files" / rel)
                old["changed"].append(rel)
            else:
                old["new"].append(rel)
    listing.write_text(json.dumps(old, indent=1), encoding="utf-8")
    for rel in todo:
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TEST / rel, game / rel)
        assert filecmp.cmp(TEST / rel, game / rel, shallow=False), rel
    s = (game / ini).read_text(encoding="utf-8")
    s = re.sub(r"(?m)^language *=.*$", "language = en", s)
    if re.search(r"(?m)^native_code *=", s):
        s = re.sub(r"(?m)^native_code *=.*$", "native_code = on", s)
    elif re.search(r"(?m)^\[mods\] *$", s):
        s = re.sub(r"(?m)^\[mods\] *$", "[mods]\nnative_code = on", s)
    else:
        s = s.rstrip("\n") + "\n\n[mods]\nnative_code = on\n"
    (game / ini).write_text(s, encoding="utf-8")
    print("installed", len(todo), "files; backup:", len(old["changed"]), "changed,", len(old["new"]), "new")

undo() if "--undo" in sys.argv else install()

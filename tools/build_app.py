"""The files the app installs: app/payload (manifest.tsv, files/, and originals/ of the files it replaces),
and the folder for installing by copy and paste: app/التثبيت اليدوي. python tools/build_app.py
Taken from the test copy, by the list tools/install.py keeps of what the Arabization changes and adds."""
import csv, hashlib, json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST, OUT = ROOT / "06_build/testgame", ROOT / "app/payload"
listing = json.loads((ROOT / "01_original/installed_backup/files.json").read_text(encoding="utf-8"))
files = sorted(r for r in listing["changed"] + listing["new"] if r != "saves/settings.ini")
mods = {f.relative_to(TEST).as_posix() for f in (TEST / "mods").rglob("*") if f.is_file()}
assert mods <= set(files), mods - set(files)  # nothing of the mods may be forgotten

texts = sum(1 for t in ("ui", "db", "ttr", "msl", "movies", "ev", "mi")
            for l in (ROOT / f"03_translation/{t}_ar.tsv").read_text(encoding="utf-8").split("\n") if l)
with open(ROOT / "08_qa/audit/diaries_review.csv", encoding="utf-8-sig", newline="") as f:
    texts += sum(1 for _ in csv.DictReader(f))

shutil.rmtree(OUT, ignore_errors=True)
lines = [f"texts\t{texts}"]
for rel in files:
    (OUT / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEST / rel, OUT / "files" / rel)
    lines.append(f"{hashlib.sha256((OUT / 'files' / rel).read_bytes()).hexdigest()}\t{rel}")
(OUT / "manifest.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

# ---- copy and paste ----
KEPT, HAND = ROOT / "01_original/installed_backup/files", ROOT / "app/التثبيت اليدوي"
shutil.rmtree(HAND, ignore_errors=True)
PASTE, SETTINGS, BACK = (HAND / n for n in ("1 - التعريب", "2 - الإعدادات", "لإزالة التعريب"))
shutil.copytree(OUT / "files", PASTE)
for rel in listing["changed"]:
    if rel in files:
        for to in (OUT / "originals", BACK):
            (to / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(KEPT / rel, to / rel)
ini = (KEPT / "saves/settings.ini").read_text(encoding="utf-8")
ini, n = re.subn(r"(?m)^language *=.*$", "language = en", ini)
assert n == 1 and "native_code" not in ini
(SETTINGS / "saves").mkdir(parents=True)
(SETTINGS / "saves/settings.ini").write_text(ini.rstrip("\n") + "\n\n[mods]\nnative_code = on\n", encoding="utf-8")
(HAND / "اقرأني.txt").write_text("""التثبيت اليدوي لتعريب Kingdom Hearts 358/2 Days (إصدار اللعبة 0.1.5)

مجلد اللعبة هو الذي فيه الملف khdays-native.exe. شغل اللعبة مرة واحدة على الأقل، ثم أغلقها قبل أن تبدأ.


التثبيت
1. افتح مجلد "1 - التعريب"، وانسخ كل ما فيه (data و mods)، والصقه في مجلد اللعبة.
   إذا سألك ويندوز فاختر: استبدال الملفات في الوجهة.
2. افتح مجلد "2 - الإعدادات"، وانسخ مجلد saves الذي فيه، والصقه في مجلد اللعبة، واختر الاستبدال.
   هذا لا يمس تقدمك المحفوظ، لكنه يرجع إعدادات اللعبة والأزرار إلى الافتراضي.

انتهيت. شغل اللعبة.

إذا كنت قد غيرت الأزرار أو الإعدادات ولا تريد أن تضيع، فاترك الخطوة 2، وافتح saves\\settings.ini بالمفكرة، ثم:
   - اجعل سطر اللغة هكذا:      language = en
   - أضف في آخر الملف سطرين:   [mods]
                               native_code = on
native_code يشغل إضافة صغيرة تظهر جملة الحوار كاملة. من دونها يكتب الكلام من اليسار.


الإزالة
1. افتح مجلد "لإزالة التعريب"، وانسخ مجلد data الذي فيه، والصقه في مجلد اللعبة، واختر الاستبدال.
2. احذف من مجلد اللعبة هذين المجلدين:  mods\\arabic  و  mods\\arabic-text


إذا ثبت التعريب بالبرنامج، فأزله بالبرنامج.


لينكس (Wine أو Proton)
الخطوات نفسها. مجلد اللعبة يكون داخل مجلد drive_c الخاص بالبيئة التي تشغلها منها.
""".replace("\\\\", "\\"), encoding="utf-8-sig", newline="\r\n")
(OUT / "manual").mkdir()
shutil.copyfile(SETTINGS / "saves/settings.ini", OUT / "manual/settings.ini")
shutil.copyfile(HAND / "اقرأني.txt", OUT / "manual/readme.txt")
print(len(files), "files,", texts, "texts")

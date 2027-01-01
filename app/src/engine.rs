//! Puts the Arabic files into the game folder and takes them out again. No window code here.
//!
//! Promises:
//! - everything is copied and hashed in a staging folder first, so a bad package or a full disk
//!   fails before the game is touched;
//! - a file that was there before is kept in `arabic-app/backup` and comes back on removal;
//! - the receipt is written before the first game file changes, so even a power cut can be undone;
//! - removal only touches files that are still exactly the ones we placed.
use sha2::{Digest, Sha256};
use std::borrow::Cow;
use std::collections::HashMap;
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

include!(concat!(env!("OUT_DIR"), "/pack.rs"));

pub const EXE: &str = "khdays-native.exe";
pub const BUILT_FOR: &str = "0.1.5";
const STATE: &str = "arabic-app";
const SETTINGS: &str = "saves/settings.ini";
/// The plugin that shows a talk line at once: optional, because it needs native code switched on.
const INSTANT: &str = "mods/arabic-text/";
const SHORTCUT: &str = "358-2 Days بالعربية.url";

pub const INSTALL: [(&str, f64); 6] = [
    ("التحقق من اللعبة", 0.06),
    ("تجهيز الملفات العربية", 0.30),
    ("حفظ الملفات الأصلية", 0.14),
    ("وضع الملفات في اللعبة", 0.28),
    ("التأكد من سلامة الملفات", 0.16),
    ("ضبط الإعدادات", 0.06),
];
pub const REMOVE: [(&str, f64); 4] = [
    ("التحقق من التثبيت", 0.10),
    ("إرجاع ملفات اللعبة", 0.65),
    ("إرجاع الإعدادات", 0.10),
    ("التنظيف", 0.15),
];

pub type Res<T> = Result<T, String>;
pub type Report<'a> = &'a dyn Fn(usize, f64);

#[derive(Default, Debug, Clone, Copy, PartialEq)]
pub struct Done {
    pub files: usize,
    pub backed_up: usize,
    pub restored: usize,
    pub left: usize,
}

#[derive(Clone, Copy)]
pub struct Options {
    pub instant: bool,
    pub shortcut: bool,
}

// ---------- the package: manifest.tsv (sha256 <tab> path), files/, originals/, manual/ ----------

pub struct Package {
    root: Option<PathBuf>, // None: inside the program
    pub files: Vec<(String, String)>, // path in the game, sha256
    pub bytes: u64,
    pub texts: u64,
}

/// A path from a list file must stay inside the game folder.
fn safe(rel: &str) -> bool {
    !rel.is_empty() && !rel.contains([':', '\\']) && rel.split('/').all(|p| !p.is_empty() && p != "." && p != "..")
}

impl Package {
    /// The package inside the program, or else the folder beside it.
    pub fn find() -> Res<Package> {
        if PACK.is_empty() {
            let exe = std::env::current_exe().map_err(say)?;
            Package::open(Some(exe.with_file_name("payload")))
        } else {
            Package::open(None)
        }
    }

    fn read(&self, name: &str) -> Option<Cow<'static, [u8]>> {
        match &self.root {
            Some(dir) => fs::read(dir.join(name)).ok().map(Cow::Owned),
            None => PACK.iter().find(|f| f.0 == name).map(|f| Cow::Borrowed(f.1)),
        }
    }

    fn put(&self, name: &str, to: &Path) -> Res<()> {
        let data = self.read(name).ok_or("ملف ناقص في حزمة التعريب.")?;
        fs::create_dir_all(to.parent().unwrap()).map_err(say)?;
        fs::write(to, data).map_err(say)
    }

    /// The folder for installing by copy and paste, in the player's downloads.
    pub fn manual(&self) -> Res<PathBuf> {
        let to = dirs::download_dir().or_else(dirs::home_dir).ok_or("لا يوجد مجلد التنزيلات.")?.join("تعريب 358-2 Days - تثبيت يدوي");
        for (rel, _) in &self.files {
            self.put(&format!("files/{rel}"), &to.join("1 - التعريب").join(rel))?;
            let original = format!("originals/{rel}");
            if self.read(&original).is_some() {
                self.put(&original, &to.join("لإزالة التعريب").join(rel))?;
            }
        }
        self.put("manual/settings.ini", &to.join("2 - الإعدادات").join(SETTINGS))?;
        self.put("manual/readme.txt", &to.join("اقرأني.txt"))?;
        Ok(to)
    }

    pub fn open(root: Option<PathBuf>) -> Res<Package> {
        let missing = "ملفات التعريب غير موجودة بجانب البرنامج (مجلد payload).";
        let mut pack = Package { root, files: vec![], bytes: 0, texts: 0 };
        let list = pack.read("manifest.tsv").and_then(|l| String::from_utf8(l.into_owned()).ok()).ok_or(missing)?;
        for line in list.lines() {
            match line.split_once('\t') {
                Some(("texts", n)) => pack.texts = n.parse().unwrap_or(0),
                Some((sha, rel)) if sha.len() == 64 && safe(rel) => {
                    pack.bytes += pack.read(&format!("files/{rel}")).ok_or(missing)?.len() as u64;
                    pack.files.push((rel.to_string(), sha.to_string()));
                }
                _ => return Err("قائمة ملفات التعريب تالفة.".into()),
            }
        }
        if pack.files.is_empty() { Err(missing.into()) } else { Ok(pack) }
    }
}

// ---------- the game ----------

pub fn looks_like_game(dir: &Path) -> bool {
    dir.is_absolute() && dir.join(EXE).is_file()
}

pub fn version(dir: &Path) -> Option<String> {
    let v = fs::read_to_string(dir.join("setup/version.txt")).ok()?;
    Some(v.trim().to_string()).filter(|v| !v.is_empty() && v.len() < 20)
}

pub fn is_installed(dir: &Path) -> bool {
    receipt_path(dir).is_file()
}

/// The port is a Windows program: on Linux it lives inside a Wine or Proton prefix.
#[cfg(not(windows))]
pub fn find_game() -> Option<PathBuf> {
    let home = dirs::home_dir()?;
    let mut prefixes = vec![home.join(".wine")];
    for (top, inside) in [
        (".steam/steam/steamapps/compatdata", "pfx"),
        (".local/share/Steam/steamapps/compatdata", "pfx"),
        (".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata", "pfx"),
        (".local/share/bottles/bottles", ""),
        (".var/app/com.usebottles.bottles/data/bottles/bottles", ""),
        ("Games", ""),
    ] {
        prefixes.extend(fs::read_dir(home.join(top)).into_iter().flatten().flatten().map(|e| e.path().join(inside)));
    }
    let name = "Kingdom Hearts 3582 Days";
    let places = prefixes.iter().flat_map(|p| ["Games", "Program Files", "Program Files (x86)", ""].map(|d| p.join("drive_c").join(d).join(name)));
    places.chain([home.join("Games").join(name)]).find(|d| looks_like_game(d))
}

#[cfg(windows)]
pub fn find_game() -> Option<PathBuf> {
    use winreg::{HKCU, HKLM};
    let mut found = vec![];
    for root in [HKLM, HKCU] {
        for key in [r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"] {
            let Ok(list) = root.open_subkey(key) else { continue };
            for name in list.enum_keys().flatten() {
                let Ok(app) = list.open_subkey(name) else { continue };
                let title: String = app.get_value("DisplayName").unwrap_or_default();
                if title.contains("358/2 Days") {
                    found.push(PathBuf::from(app.get_value::<String, _>("InstallLocation").unwrap_or_default()));
                }
            }
        }
    }
    found.extend(["C", "D", "E", "F"].map(|d| PathBuf::from(format!(r"{d}:\Games\Kingdom Hearts 3582 Days"))));
    found.into_iter().find(|d| looks_like_game(d))
}

#[cfg(not(windows))]
fn is_running() -> bool {
    let named = |p: PathBuf| fs::read(p.join("cmdline")).is_ok_and(|c| String::from_utf8_lossy(&c).split('\0').next().is_some_and(|a| a.ends_with(EXE)));
    fs::read_dir("/proc").into_iter().flatten().flatten().any(|e| named(e.path()))
}

#[cfg(windows)]
fn is_running() -> bool {
    use std::os::windows::process::CommandExt;
    let out = Command::new("tasklist").args(["/NH", "/FI", &format!("IMAGENAME eq {EXE}")]).creation_flags(0x0800_0000).output();
    out.is_ok_and(|o| String::from_utf8_lossy(&o.stdout).to_lowercase().contains(EXE))
}

pub fn launch(dir: &Path) -> Res<()> {
    Command::new(dir.join(EXE)).current_dir(dir).spawn().map(|_| ()).map_err(say)
}

fn check(dir: &Path) -> Res<()> {
    if !looks_like_game(dir) {
        return Err(format!("لا يوجد الملف {EXE} في هذا المجلد."));
    }
    if !cfg!(test) && is_running() {
        return Err("اللعبة مفتوحة الآن. أغلقها ثم حاول مرة أخرى.".into());
    }
    Ok(())
}

// ---------- small file work ----------

fn say(e: std::io::Error) -> String {
    match e.kind() {
        std::io::ErrorKind::PermissionDenied => "لا توجد صلاحية للكتابة في مجلد اللعبة، أو أن أحد ملفاتها مفتوح في برنامج آخر.".into(),
        std::io::ErrorKind::StorageFull => "لا توجد مساحة كافية على القرص.".into(),
        _ => format!("خطأ في الملفات: {e}"),
    }
}

fn hash(path: &Path) -> Res<String> {
    let (mut f, mut sha, mut buf) = (fs::File::open(path).map_err(say)?, Sha256::new(), vec![0; 1 << 16]);
    loop {
        match f.read(&mut buf).map_err(say)? {
            0 => break,
            n => sha.update(&buf[..n]),
        }
    }
    Ok(sha.finalize().iter().map(|b| format!("{b:02x}")).collect())
}

fn copy(from: &Path, to: &Path) -> Res<()> {
    fs::create_dir_all(to.parent().unwrap()).map_err(say)?;
    fs::copy(from, to).map(|_| ()).map_err(say)
}

/// Write beside the target, then swap it in: a cut in the middle never leaves half a file.
fn write_whole(path: &Path, text: &str) -> Res<()> {
    fs::create_dir_all(path.parent().unwrap()).map_err(say)?;
    let part = path.with_extension("part");
    let mut f = fs::File::create(&part).map_err(say)?;
    f.write_all(text.as_bytes()).and_then(|_| f.sync_all()).map_err(say)?;
    drop(f);
    fs::rename(&part, path).map_err(say)
}

/// Removes the folders of a file that are now empty, never the top one.
fn prune(dir: &Path, rel: &str) {
    let mut p = Path::new(rel).parent();
    while let Some(d) = p.filter(|d| d.components().count() > 1) {
        if fs::remove_dir(dir.join(d)).is_err() {
            break;
        }
        p = d.parent();
    }
}

// ---------- the receipt ----------

fn state(dir: &Path) -> PathBuf {
    dir.join(STATE)
}
fn receipt_path(dir: &Path) -> PathBuf {
    state(dir).join("receipt.tsv")
}
fn backup(dir: &Path, rel: &str) -> PathBuf {
    state(dir).join("backup").join(rel)
}

#[derive(Default)]
struct Receipt {
    files: Vec<(String, String)>,
    backups: Vec<String>,
    settings: Vec<(String, Option<String>)>, // key, the player's own value (None: it was not there)
    shortcut: Option<String>,
}

impl Receipt {
    fn load(dir: &Path) -> Res<Option<Receipt>> {
        if !is_installed(dir) {
            return Ok(None);
        }
        let mut r = Receipt::default();
        for line in fs::read_to_string(receipt_path(dir)).map_err(say)?.lines() {
            match line.split('\t').collect::<Vec<_>>()[..] {
                ["F", rel, sha] if safe(rel) => r.files.push((rel.into(), sha.into())),
                ["B", rel] if safe(rel) => r.backups.push(rel.into()),
                ["S", key, "=", old] => r.settings.push((key.into(), Some(old.into()))),
                ["S", key, "-"] => r.settings.push((key.into(), None)),
                ["L", path] => r.shortcut = Some(path.into()),
                ["V", ..] => {}
                _ => return Err("سجل التثبيت تالف، فلم يلمس البرنامج أي ملف.".into()),
            }
        }
        Ok(Some(r))
    }

    fn save(&self, dir: &Path) -> Res<()> {
        let mut t = format!("V\t1\t{BUILT_FOR}\n");
        self.files.iter().for_each(|(rel, sha)| t += &format!("F\t{rel}\t{sha}\n"));
        self.backups.iter().for_each(|rel| t += &format!("B\t{rel}\n"));
        for (key, old) in &self.settings {
            t += &match old {
                Some(v) => format!("S\t{key}\t=\t{v}\n"),
                None => format!("S\t{key}\t-\n"),
            };
        }
        self.shortcut.iter().for_each(|p| t += &format!("L\t{p}\n"));
        write_whole(&receipt_path(dir), &t)
    }
}

// ---------- settings.ini ----------

/// Sets `key` in `section` ("" is the top of the file); None takes the line out. Gives back the old value.
fn set_key(text: &mut String, section: &str, key: &str, value: Option<&str>) -> Option<String> {
    let eol = if text.contains("\r\n") { "\r\n" } else { "\n" };
    let mut lines: Vec<String> = text.lines().map(String::from).collect();
    let head = |l: &str| l.trim().strip_prefix('[').and_then(|l| l.strip_suffix(']')).map(|l| l.trim().to_string());
    let start = if section.is_empty() { Some(0) } else { lines.iter().position(|l| head(l).as_deref() == Some(section)).map(|i| i + 1) };
    let end = start.map(|s| (s..lines.len()).find(|&i| head(&lines[i]).is_some()).unwrap_or(lines.len()));
    let at = start.zip(end).and_then(|(s, e)| (s..e).find(|&i| lines[i].split_once('=').is_some_and(|(k, _)| k.trim() == key)));
    let old = at.map(|i| lines[i].split_once('=').unwrap().1.trim().to_string());
    match (at, value) {
        (Some(i), Some(v)) => lines[i] = format!("{key} = {v}"),
        (Some(i), None) => {
            lines.remove(i);
            let (s, e) = (start.unwrap(), end.unwrap() - 1);
            if !section.is_empty() && lines[s..e].iter().all(|l| l.trim().is_empty()) {
                lines.drain(s - 1..e); // the section held nothing else
                while lines.last().is_some_and(|l| l.trim().is_empty()) {
                    lines.pop();
                }
            }
        }
        (None, Some(v)) => match start {
            Some(s) => lines.insert(s, format!("{key} = {v}")),
            None => lines.extend([String::new(), format!("[{section}]"), format!("{key} = {v}")]),
        },
        (None, None) => {}
    }
    *text = lines.join(eol) + eol;
    old
}

fn section_of(key: &str) -> &'static str {
    if key == "native_code" { "mods" } else { "" }
}

fn put_settings_back(dir: &Path, r: &Receipt) -> Res<()> {
    let path = dir.join(SETTINGS);
    if r.settings.is_empty() || !path.is_file() {
        return Ok(());
    }
    let mut text = fs::read_to_string(&path).map_err(say)?;
    for (key, old) in &r.settings {
        set_key(&mut text, section_of(key), key, old.as_deref());
    }
    write_whole(&path, &text)
}

// ---------- install ----------

pub fn install(pack: &Package, dir: &Path, opt: Options, report: Report) -> Res<Done> {
    report(0, 0.0);
    check(dir)?;
    let files: Vec<_> = pack.files.iter().filter(|(rel, _)| opt.instant || !rel.starts_with(INSTANT)).collect();
    // the game unpacks its data by itself on its first start
    if files.iter().any(|(rel, _)| rel.starts_with("data/") && !dir.join(rel).is_file()) {
        return Err("بيانات اللعبة ناقصة أو من نسخة مختلفة. شغل اللعبة مرة واحدة، أغلقها، ثم حاول مرة أخرى.".into());
    }
    let old = Receipt::load(dir)?.unwrap_or_default();
    report(0, 1.0);

    // 1. stage
    let stage = state(dir).join("staging");
    let _ = fs::remove_dir_all(&stage);
    let staged = (|| {
        for (i, (rel, sha)) in files.iter().enumerate() {
            pack.put(&format!("files/{rel}"), &stage.join(rel))?;
            if hash(&stage.join(rel))? != *sha {
                return Err(format!("ملف تالف في حزمة التعريب: {rel}"));
            }
            report(1, (i + 1) as f64 / files.len() as f64);
        }
        Ok(())
    })();
    if let Err(e) = staged {
        let _ = fs::remove_dir_all(&stage);
        tidy(dir);
        return Err(format!("{e}\nلم يتغير أي ملف في اللعبة."));
    }

    // from here on a failure takes everything back
    let ours: HashMap<_, _> = old.files.iter().map(|(a, b)| (a.as_str(), b.as_str())).collect();
    let mut now = Receipt { settings: old.settings.clone(), shortcut: old.shortcut.clone(), ..Default::default() };
    let mut done = Done { files: files.len(), ..Default::default() };
    let work = (|| {
        // 2. keep what is there; a file we placed earlier already has its original kept
        for (i, (rel, sha)) in files.iter().enumerate() {
            let target = dir.join(rel);
            if old.backups.contains(rel) && backup(dir, rel).is_file() {
                now.backups.push(rel.clone());
            } else if target.is_file() && !ours.contains_key(rel.as_str()) && hash(&target)? == *sha {
                // pasted by hand before: what it replaced comes from the package
                let original = format!("originals/{rel}");
                if pack.read(&original).is_some() {
                    pack.put(&original, &backup(dir, rel))?;
                    now.backups.push(rel.clone());
                    done.backed_up += 1;
                } else if rel.starts_with("data/") {
                    return Err("التعريب منسوخ في اللعبة من قبل، وملفاتها الأصلية غير موجودة في الحزمة.".to_string());
                }
            } else if target.is_file() && ours.get(rel.as_str()).is_none_or(|o| hash(&target).is_ok_and(|h| h != *o)) {
                copy(&target, &backup(dir, rel))?;
                if hash(&target)? != hash(&backup(dir, rel))? {
                    return Err("تعذر حفظ نسخة من ملفات اللعبة.".to_string());
                }
                now.backups.push(rel.clone());
                done.backed_up += 1;
            }
            now.files.push((rel.clone(), sha.clone()));
            report(2, (i + 1) as f64 / files.len() as f64);
        }
        // files of an older version that this one no longer has stay listed until they are gone
        let extra: Vec<_> = old.files.iter().filter(|(rel, _)| !files.iter().any(|f| f.0 == *rel)).cloned().collect();
        let mut both = Receipt { files: [now.files.clone(), extra.clone()].concat(), backups: now.backups.clone(), settings: now.settings.clone(), shortcut: now.shortcut.clone() };
        both.backups.extend(old.backups.iter().filter(|b| extra.iter().any(|f| f.0 == **b)).cloned());
        both.save(dir)?;
        for f in &extra {
            take_out(dir, f, &both.backups)?;
        }

        // 3. place
        for (i, (rel, _)) in files.iter().enumerate() {
            let target = dir.join(rel);
            fs::create_dir_all(target.parent().unwrap()).map_err(say)?;
            fs::rename(stage.join(rel), &target).map_err(say)?;
            report(3, (i + 1) as f64 / files.len() as f64);
        }
        // 4. read back
        for (i, (rel, sha)) in files.iter().enumerate() {
            if hash(&dir.join(rel))? != *sha {
                return Err(format!("ملف لم يكتب سليما: {rel}"));
            }
            report(4, (i + 1) as f64 / files.len() as f64);
        }
        // 5. settings: the Arabic takes the place of the English, and the plugin needs native code
        report(5, 0.0);
        let path = dir.join(SETTINGS);
        let mut text = if path.is_file() { fs::read_to_string(&path).map_err(say)? } else { "version = 1\n".into() };
        let mut want = vec![("language", "en")];
        if opt.instant {
            want.push(("native_code", "on"));
        } else if let Some(i) = now.settings.iter().position(|s| s.0 == "native_code") {
            let (key, was) = now.settings.remove(i);
            set_key(&mut text, section_of(&key), &key, was.as_deref());
        }
        for (key, value) in want {
            let was = set_key(&mut text, section_of(key), key, Some(value));
            if !now.settings.iter().any(|s| s.0 == key) {
                now.settings.push((key.into(), was));
            }
        }
        now.save(dir)?;
        write_whole(&path, &text)
    })();
    let _ = fs::remove_dir_all(&stage);
    if let Err(e) = work {
        let back = undo(dir, &|_, _| {}).is_ok();
        return Err(format!("{e}\n{}", if back { "أعيدت اللعبة كما كانت." } else { "لم تكتمل إعادة اللعبة كما كانت. أغلقها ثم اختر إزالة التعريب." }));
    }
    if opt.shortcut && let Ok(path) = shortcut(dir) {
        now.shortcut = Some(path);
        let _ = now.save(dir); // a courtesy: never undoes a good install
    }
    report(5, 1.0);
    Ok(done)
}

fn shortcut(dir: &Path) -> Res<String> {
    let path = dirs::desktop_dir().ok_or("")?.join(SHORTCUT);
    let exe = dir.join(EXE).display().to_string();
    let url = exe.replace('%', "%25").replace(' ', "%20").replace('#', "%23").replace('\\', "/");
    let text = format!("[InternetShortcut]\r\nURL=file:///{url}\r\nIconFile={exe}\r\nIconIndex=0\r\n");
    let utf16: Vec<u8> = std::iter::once(0xFEFF).chain(text.encode_utf16()).flat_map(u16::to_le_bytes).collect();
    fs::write(&path, utf16).map_err(say)?;
    Ok(path.display().to_string())
}

// ---------- remove ----------

/// One file back to what it was. False: it is no longer ours, so it was left alone.
fn take_out(dir: &Path, (rel, sha): &(String, String), backups: &[String]) -> Res<bool> {
    let (target, kept) = (dir.join(rel), backup(dir, rel));
    let has_backup = backups.contains(rel) && kept.is_file();
    if target.is_file() {
        let now = hash(&target)?;
        if has_backup && now == hash(&kept)? {
            fs::remove_file(&kept).map_err(say)?;
            return Ok(true);
        }
        if now != *sha {
            return Ok(false);
        }
    }
    if has_backup {
        fs::create_dir_all(target.parent().unwrap()).map_err(say)?;
        fs::rename(&kept, &target).map_err(say)?;
    } else if target.is_file() {
        fs::remove_file(&target).map_err(say)?;
        prune(dir, rel);
    }
    Ok(true)
}

fn tidy(dir: &Path) {
    fn empty(d: &Path) {
        for e in fs::read_dir(d).into_iter().flatten().flatten() {
            if e.path().is_dir() {
                empty(&e.path());
            }
        }
        let _ = fs::remove_dir(d); // only works on an empty folder
    }
    empty(&state(dir));
}

fn undo(dir: &Path, report: Report) -> Res<Done> {
    let r = Receipt::load(dir)?.ok_or("لا يوجد تعريب مثبت في هذا المجلد.")?;
    report(0, 1.0);
    let mut done = Done::default();
    for (i, f) in r.files.iter().enumerate() {
        let kept = backup(dir, &f.0).is_file();
        if !take_out(dir, f, &r.backups)? {
            done.left += 1;
        } else if kept {
            done.restored += 1;
        } else {
            done.files += 1;
        }
        report(1, (i + 1) as f64 / r.files.len().max(1) as f64);
    }
    put_settings_back(dir, &r)?;
    report(2, 1.0);
    if let Some(s) = r.shortcut.filter(|s| s.ends_with(SHORTCUT)) {
        let _ = fs::remove_file(s);
    }
    fs::remove_file(receipt_path(dir)).map_err(say)?;
    tidy(dir);
    report(3, 1.0);
    Ok(done)
}

pub fn remove(dir: &Path, report: Report) -> Res<Done> {
    report(0, 0.0);
    check(dir)?;
    undo(dir, report).map_err(|e| format!("{e}\nيمكنك إعادة المحاولة، فلن يضيع شيء."))
}

#[cfg(test)]
mod tests {
    use super::*;

    const INI: &str = "# top\nversion = 1\nlanguage = system\nlog = on\n\n[keyboard]\nup = W\n";

    /// A small game and a package that changes one file and adds two.
    fn world(name: &str) -> (PathBuf, Package) {
        let root = std::env::temp_dir().join(format!("khdays-arabic-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&root);
        let (game, pack) = (root.join("game"), root.join("payload"));
        for (rel, text) in [(EXE, "exe"), ("data/a.bin", "english"), (SETTINGS, INI), ("mods/other/m.txt", "x")] {
            fs::create_dir_all(game.join(rel).parent().unwrap()).unwrap();
            fs::write(game.join(rel), text).unwrap();
        }
        package(&pack, &[("data/a.bin", "عربي"), ("mods/arabic/files/b.bin", "جديد"), ("mods/arabic-text/mod.ini", "plugin")]);
        let p = Package::open(Some(pack)).unwrap();
        (game, p)
    }

    fn package(pack: &Path, files: &[(&str, &str)]) {
        let mut list = "texts\t5\n".to_string();
        for (rel, text) in files {
            let f = pack.join("files").join(rel);
            fs::create_dir_all(f.parent().unwrap()).unwrap();
            fs::write(&f, text).unwrap();
            list += &format!("{}\t{rel}\n", hash(&f).unwrap());
        }
        fs::write(pack.join("manifest.tsv"), list).unwrap();
    }

    fn tree(dir: &Path) -> Vec<(String, String)> {
        let (mut out, mut todo) = (vec![], vec![dir.to_path_buf()]);
        while let Some(d) = todo.pop() {
            out.push((d.display().to_string(), "dir".into()));
            for e in fs::read_dir(d).unwrap().flatten() {
                if e.path().is_dir() { todo.push(e.path()) } else { out.push((e.path().display().to_string(), hash(&e.path()).unwrap())) }
            }
        }
        out.sort();
        out
    }

    const ALL: Options = Options { instant: true, shortcut: false };
    const QUIET: Report = &|_, _| {};

    #[test]
    fn install_twice_then_remove_gives_the_same_game() {
        let (game, pack) = world("round");
        let before = tree(&game);
        assert_eq!(install(&pack, &game, ALL, QUIET).unwrap(), Done { files: 3, backed_up: 1, ..Default::default() });
        assert_eq!(fs::read_to_string(game.join("data/a.bin")).unwrap(), "عربي");
        let ini = fs::read_to_string(game.join(SETTINGS)).unwrap();
        assert!(ini.contains("language = en\n") && ini.ends_with("[mods]\nnative_code = on\n"), "{ini}");
        assert_eq!(install(&pack, &game, ALL, QUIET).unwrap().backed_up, 0);
        assert_eq!(remove(&game, QUIET).unwrap(), Done { files: 2, restored: 1, ..Default::default() });
        assert_eq!(tree(&game), before);
    }

    #[test]
    fn without_the_plugin_native_code_stays_off() {
        let (game, pack) = world("plain");
        let before = tree(&game);
        install(&pack, &game, ALL, QUIET).unwrap();
        install(&pack, &game, Options { instant: false, shortcut: false }, QUIET).unwrap();
        assert!(!game.join("mods/arabic-text").exists());
        assert!(!fs::read_to_string(game.join(SETTINGS)).unwrap().contains("native_code"));
        remove(&game, QUIET).unwrap();
        assert_eq!(tree(&game), before);
    }

    #[test]
    fn a_failure_in_the_middle_gives_the_game_back() {
        let (game, pack) = world("fail");
        fs::create_dir_all(game.join("mods/arabic/files/b.bin")).unwrap(); // a folder where a file must go
        let before = tree(&game);
        let e = install(&pack, &game, ALL, QUIET).unwrap_err();
        assert!(e.contains("أعيدت اللعبة كما كانت"), "{e}");
        assert_eq!(tree(&game), before);
    }

    #[test]
    fn a_game_made_arabic_by_hand_gets_its_originals_back() {
        let (game, pack) = world("pasted");
        let before = tree(&game);
        let paste = || pack.files.iter().for_each(|(rel, _)| pack.put(&format!("files/{rel}"), &game.join(rel)).unwrap());
        paste();
        assert!(install(&pack, &game, ALL, QUIET).is_err()); // without originals it must not pretend
        let root = pack.root.as_ref().unwrap();
        fs::create_dir_all(root.join("originals/data")).unwrap();
        fs::write(root.join("originals/data/a.bin"), "english").unwrap();
        paste();
        assert_eq!(install(&pack, &game, ALL, QUIET).unwrap().backed_up, 1);
        remove(&game, QUIET).unwrap();
        assert_eq!(tree(&game), before);
    }

    #[test]
    fn a_damaged_package_never_touches_the_game() {
        let (game, pack) = world("damaged");
        fs::write(pack.root.as_ref().unwrap().join("files/data/a.bin"), "x").unwrap();
        let before = tree(&game);
        assert!(install(&pack, &game, ALL, QUIET).is_err());
        assert_eq!(tree(&game), before);
    }

    #[test]
    fn a_file_changed_later_is_left_alone() {
        let (game, pack) = world("changed");
        install(&pack, &game, ALL, QUIET).unwrap();
        fs::write(game.join("data/a.bin"), "update").unwrap();
        fs::write(game.join(SETTINGS), fs::read_to_string(game.join(SETTINGS)).unwrap().replace("up = W", "up = I")).unwrap();
        assert_eq!(remove(&game, QUIET).unwrap().left, 1);
        assert_eq!(fs::read_to_string(game.join("data/a.bin")).unwrap(), "update");
        assert_eq!(fs::read_to_string(game.join(SETTINGS)).unwrap(), INI.replace("up = W", "up = I"));
    }

    #[test]
    fn paths_stay_inside_the_game() {
        assert!(safe("data/a.bin"));
        for bad in ["", "../a", "a/../../b", "C:/a", "/a", "a\\..\\b", "a//b"] {
            assert!(!safe(bad), "{bad}");
        }
    }
}

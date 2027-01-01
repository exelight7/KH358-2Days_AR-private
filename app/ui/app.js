"use strict";
const $ = id => document.getElementById(id), pages = [...document.querySelectorAll(".page")], stops = [...document.querySelectorAll("#line li")];
const number = n => n.toLocaleString("en-US");
const tell = (cmd, more) => window.ipc ? ipc.postMessage(JSON.stringify({ cmd, ...more })) : window.fakeApp?.(cmd, more);
let page = 0, folder = {}, info = {}, job = "install", task = -1, shown = 0, target = 0, result = null;

function go(to) {
  page = to;
  document.body.dataset.page = to;
  pages.forEach((p, i) => { p.classList.toggle("on", i === to); p.inert = i !== to; });
  stops.forEach((s, i) => { s.classList.toggle("on", i === to); s.classList.toggle("past", i < to); s.classList.toggle("gone", i < to && to < 3); });
  $("next").textContent = ["لنبدأ", "التالي", "ثبت التعريب"][to] ?? "";
  $("go").inert = to > 2;
  ready();
}
const ready = () => $("next").disabled = !!info.error || page === 1 && !folder.found;

function showFolder(f) {
  folder = f;
  if ($("path").value.trim() !== f.path && document.activeElement !== $("path")) $("path").value = f.path;
  const other = f.found && f.version && f.version !== f.builtFor;
  $("status").textContent = info.error ? info.error : !f.path ? "لم تختر مجلدا بعد."
    : !f.found ? "لا يوجد الملف khdays-native.exe في هذا المجلد."
    : other ? `إصدار لعبتك ${f.version}، والتعريب مبني للإصدار ${f.builtFor}. قد لا يعمل بعضه.`
    : f.installed ? "اللعبة هنا، والتعريب مثبت فيها. المتابعة تحدثه." : "وجدنا اللعبة. كل شيء جاهز.";
  const edge = info.error || f.path && (!f.found || other) ? "#ffc46b" : f.found ? "#b9dc8c" : "";
  for (const el of [$("pick"), $("status")]) edge ? el.style.setProperty("--edge", edge) : el.style.removeProperty("--edge");
  $("status").classList.toggle("set", !!edge);
  $("built").textContent = f.builtFor; $("yours").textContent = f.version ?? "—";
  $("remove").hidden = !f.installed;
  ready();
}

function begin(what) {
  job = what; task = -1; shown = target = 0; result = null; $("bar").style.transform = "scaleX(0)";
  pages[3].classList.remove("bad"); $("retry").hidden = true; $("log").textContent = ""; $("percent").textContent = 0;
  setTask(0); go(3); $("close").disabled = true;
  setTimeout(() => tell(job, { path: folder.path, instant: $("instant").checked, shortcut: $("shortcut").checked }), 900);
}
function setTask(i) {
  if (i === task) return;
  const names = info[job] ?? [];
  if (task >= 0 && names[task]) { $("log").textContent = `تم: ${names[task]}`; }
  task = i; $("task").textContent = names[i] ?? "";
}
function finish() {
  const r = result, gone = job === "remove";
  $("doneTitle").textContent = gone ? "رجعت اللعبة كما كانت" : "اللعبة صارت بالعربية";
  $("doneLead").textContent = gone ? "أزيل التعريب. يمكنك تثبيته من جديد متى شئت." : "كل شيء في مكانه. استمتع باللعب.";
  $("doneNote").textContent = gone
    ? `ملفات رجعت لأصلها: ${r.restored}، وملفات حذفت: ${r.files}` + (r.left ? `، وملفات تغيرت بعد التثبيت فتركناها: ${r.left}` : "")
    : `الملفات المثبتة: ${r.files}` + (r.backedUp ? `، والملفات الأصلية المحفوظة: ${r.backedUp}` : "");
  $("play").hidden = gone || info.windows === false;
  go(4);
}

// the number follows the real progress smoothly and never runs ahead of it
let before = 0;
(function step(at = 0) {
  const dt = Math.min(.25, (at - before) / 1000); before = at;
  if (page === 3 && shown < target) {
    shown = Math.min(target, shown + .12 * dt + (target - shown) * (1 - Math.exp(-6 * dt)));
    $("bar").style.transform = `scaleX(${shown})`; $("percent").textContent = Math.floor(shown * 100 + 1e-6);
    if (result && shown >= 1) { setTask((info[job] ?? []).length); setTimeout(finish, 900); }
  }
  requestAnimationFrame(step);
})();

window.fromApp = m => {
  if (m.type === "start") {
    info = m; $("demo").hidden = !m.demo; $("shortcutRow").hidden = m.windows === false;
    $("files").textContent = m.files; $("size").textContent = m.bytes ? `${Math.max(1, Math.round(m.bytes / 1048576))} ميغابايت` : "—";
    const t0 = performance.now(), count = t => { const k = Math.min(1, (t - t0) / 1400); $("texts").textContent = number(Math.round(m.texts * (1 - (1 - k) ** 3))); if (k < 1) requestAnimationFrame(count); };
    requestAnimationFrame(count);
    showFolder(m.folder);
  } else if (m.type === "manual") { $("manualNote").textContent = m.error ?? "حفظنا مجلد «تعريب 358-2 Days - تثبيت يدوي» في التنزيلات، وفتحناه لك."; $("manualNote").hidden = false; }
  else if (m.type === "folder") { if (page < 3) { if (!m.typed) $("path").blur(); showFolder(m); } }
  else if (m.type === "progress") { target = m.all; setTask(m.task); }
  else if (m.type === "done") { $("close").disabled = false; result = m; target = 1; if (shown >= 1) shown = .999; }
  else if (m.type === "failed") {
    $("close").disabled = false; target = shown;
    pages[3].classList.add("bad"); $("task").textContent = job === "remove" ? "لم تكتمل الإزالة" : "لم يكتمل التثبيت";
    $("log").textContent = m.text; $("retry").hidden = false; $("again").focus();
  }
};

$("next").onclick = () => page === 2 ? begin("install") : go(page + 1);
$("prev").onclick = () => go(page - 1);
stops.forEach((s, i) => s.onclick = () => { if (i < page && page < 3) go(i); });
$("browse").onclick = () => tell("browse", { path: $("path").value });
let typing; $("path").oninput = () => { clearTimeout(typing); typing = setTimeout(() => tell("type", { path: $("path").value }), 250); };
$("remove").onclick = () => begin("remove");
$("again").onclick = () => begin(job);
$("back2").onclick = () => { go(1); tell("look", { path: folder.path }); };
$("play").onclick = () => tell("play", { path: folder.path });
$("finish").onclick = $("close").onclick = () => tell("close");
$("manual").onclick = () => tell("manual");
$("min").onclick = () => tell("minimize");
addEventListener("mousedown", e => { if (e.button === 0 && !e.target.closest("button, input, label, li")) tell("drag"); });
addEventListener("keydown", e => {
  if (e.target.matches("button, input") || page > 2) return;
  if (e.key === "Enter" && !$("next").disabled) $("next").click(); else if (e.key === "Escape" && page) go(page - 1);
});
addEventListener("contextmenu", e => { if (!e.target.matches("#path")) e.preventDefault(); });
go(0);
tell("ready");

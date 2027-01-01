#![windows_subsystem = "windows"]
//! The window: a page drawn by WebView2 (ui/), and the messages between it and the engine.
mod engine;

use serde_json::{Value, json};
use std::borrow::Cow;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::time::{Duration, Instant};
use tao::{
    dpi::LogicalSize,
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy},
    window::WindowBuilder,
};
use wry::{WebViewBuilder, http::Response};

enum Ask {
    Page(Value), // a message for the page
    Drag,
    Minimize,
    Close,
    Browse(String),
}

/// Files are moving: closing now would leave the work half done.
static WORKING: AtomicBool = AtomicBool::new(false);

/// `--demo`: every screen and the same pace, but no file is ever written and the game is not started.
fn demo() -> bool {
    std::env::args().any(|a| a == "--demo")
}

fn look(dir: &str) -> Value {
    let p = Path::new(dir);
    let found = engine::looks_like_game(p);
    json!({"type": "folder", "path": dir, "found": found, "builtFor": engine::BUILT_FOR,
           "version": engine::version(p).filter(|_| found), "installed": found && engine::is_installed(p)})
}

fn start() -> Value {
    let pack = engine::Package::find();
    let names = |t: &[(&'static str, f64)]| t.iter().map(|x| x.0).collect::<Vec<_>>();
    json!({"type": "start", "demo": demo(), "windows": cfg!(windows), "error": pack.as_ref().err(),
           "texts": pack.as_ref().map_or(0, |p| p.texts), "files": pack.as_ref().map_or(0, |p| p.files.len()),
           "bytes": pack.as_ref().map_or(0, |p| p.bytes),
           "install": names(&engine::INSTALL), "remove": names(&engine::REMOVE),
           "folder": look(engine::find_game().map(|p| p.display().to_string()).unwrap_or_default().trim_end_matches('\\'))})
}

fn work(msg: Value, out: EventLoopProxy<Ask>) {
    if WORKING.swap(true, SeqCst) {
        return;
    }
    std::thread::spawn(move || {
        let send = |v| drop(out.send_event(Ask::Page(v)));
        let removing = msg["cmd"] == "remove";
        let tasks: &[(&str, f64)] = if removing { &engine::REMOVE } else { &engine::INSTALL };
        // never faster than the eye can follow: each task takes a moment of its own
        let began = Instant::now();
        let report = |task: usize, part: f64| {
            let all = tasks[..task].iter().map(|t| t.1).sum::<f64>() + tasks[task].1 * part;
            let due = Duration::from_secs_f64(all * 4.0);
            if let Some(wait) = due.checked_sub(began.elapsed()) {
                std::thread::sleep(wait);
            }
            send(json!({"type": "progress", "task": task, "all": all}));
        };
        let dir = PathBuf::from(msg["path"].as_str().unwrap_or_default());
        let option = |name: &str| msg[name] == true;
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            if demo() {
                (0..tasks.len()).for_each(|t| report(t, 1.0));
                let p = engine::Package::find()?;
                let old = p.files.iter().filter(|f| f.0.starts_with("data/")).count();
                let new = p.files.len() - old;
                Ok(if removing { engine::Done { files: new, restored: old, ..Default::default() } } else { engine::Done { files: p.files.len(), backed_up: old, ..Default::default() } })
            } else if removing {
                engine::remove(&dir, &report)
            } else {
                let opt = engine::Options { instant: option("instant"), shortcut: option("shortcut") };
                engine::Package::find().and_then(|p| engine::install(&p, &dir, opt, &report))
            }
        }));
        WORKING.store(false, SeqCst);
        send(match result {
            Ok(Ok(d)) => json!({"type": "done", "files": d.files, "backedUp": d.backed_up, "restored": d.restored, "left": d.left}),
            Ok(Err(e)) => json!({"type": "failed", "text": e}),
            Err(_) => json!({"type": "failed", "text": "خطأ غير متوقع في البرنامج. حاول مرة أخرى."}),
        });
    });
}

fn hear(body: &str, out: &EventLoopProxy<Ask>) {
    let Ok(msg) = serde_json::from_str::<Value>(body) else { return };
    let path = || msg["path"].as_str().unwrap_or_default().trim().trim_end_matches(['\\', '/']).to_string();
    let _ = match msg["cmd"].as_str().unwrap_or_default() {
        "ready" => out.send_event(Ask::Page(start())),
        "look" => out.send_event(Ask::Page(look(&path()))),
        "type" => {
            let mut v = look(&path());
            v["typed"] = json!(true); // the page leaves the box alone while the player types
            out.send_event(Ask::Page(v))
        }
        "drag" => out.send_event(Ask::Drag),
        "minimize" => out.send_event(Ask::Minimize),
        "manual" => {
            let made = engine::Package::find().and_then(|p| p.manual());
            if let Ok(dir) = &made {
                let _ = std::process::Command::new(if cfg!(windows) { "explorer" } else { "xdg-open" }).arg(dir).spawn();
            }
            out.send_event(Ask::Page(json!({"type": "manual", "error": made.err()})))
        }
        "close" => out.send_event(Ask::Close),
        "browse" => out.send_event(Ask::Browse(path())),
        "install" | "remove" => {
            work(msg, out.clone());
            return;
        }
        "play" => {
            if !demo() {
                let _ = engine::launch(Path::new(&path()));
            }
            out.send_event(Ask::Close)
        }
        _ => return,
    };
}

fn file(path: &str) -> Option<(&'static str, &'static [u8])> {
    Some(match path {
        "/" => ("text/html; charset=utf-8", include_bytes!("../ui/index.html")),
        "/style.css" => ("text/css; charset=utf-8", include_bytes!("../ui/style.css")),
        "/art.jpg" => ("image/jpeg", include_bytes!("../ui/art.jpg")),
        "/back.jpg" => ("image/jpeg", include_bytes!("../ui/back.jpg")),
        "/logo.png" => ("image/png", include_bytes!("../ui/logo.png")),
        "/app.js" => ("text/javascript; charset=utf-8", include_bytes!("../ui/app.js")),
        "/fonts/Cairo-400.ttf" => ("font/ttf", include_bytes!("../ui/fonts/Cairo-400.ttf")),
        "/fonts/Cairo-700.ttf" => ("font/ttf", include_bytes!("../ui/fonts/Cairo-700.ttf")),
        "/fonts/Cairo-900.ttf" => ("font/ttf", include_bytes!("../ui/fonts/Cairo-900.ttf")),
        _ => return None,
    })
}

fn main() {
    let events = EventLoopBuilder::<Ask>::with_user_event().build();
    let out = events.create_proxy();
    let size = LogicalSize::new(1180.0, 700.0);
    let builder = WindowBuilder::new();
    #[cfg(windows)]
    let builder = tao::platform::windows::WindowBuilderExtWindows::with_undecorated_shadow(builder, true);
    let window = builder
        .with_title("تعريب 358/2 Days")
        .with_inner_size(size)
        .with_resizable(false)
        .with_maximizable(false)
        .with_decorations(false)
        .with_visible(cfg!(not(windows))) // on Windows it waits for its page, so no empty window flashes
        .build(&events)
        .expect("window");
    if let Some(m) = window.current_monitor() {
        let (s, w, p) = (m.size(), size.to_physical::<u32>(m.scale_factor()), m.position()); // Linux has no size yet
        window.set_outer_position(tao::dpi::PhysicalPosition::new(
            p.x + (s.width as i32 - w.width as i32) / 2,
            p.y + (s.height as i32 - w.height as i32) / 2,
        ));
    }
    // WebView2 keeps its own files here, not beside the program
    let mut context = wry::WebContext::new(dirs::data_local_dir().map(|d| d.join("khdays-arabic")));
    let ears = out.clone();
    let web = WebViewBuilder::new_with_web_context(&mut context)
        .with_background_color((27, 16, 10, 255))
        .with_custom_protocol("app".into(), |_, ask| match file(ask.uri().path()) {
            Some((kind, data)) => Response::builder().header("Content-Type", kind).body(Cow::Borrowed(data)).unwrap(),
            None => Response::builder().status(404).body(Cow::Borrowed(&b""[..])).unwrap(),
        })
        .with_url("app://localhost/")
        .with_navigation_handler(|url| url.starts_with("http://app.localhost/") || url.starts_with("app://"))
        .with_ipc_handler(move |ask| hear(ask.body(), &ears));
    #[cfg(windows)]
    let built = web.build(&window);
    #[cfg(not(windows))]
    let built = {
        use {tao::platform::unix::WindowExtUnix, wry::WebViewBuilderExtUnix};
        web.build_gtk(window.default_vbox().expect("box"))
    };
    let view = match built {
        Ok(v) => v,
        Err(e) => {
            rfd::MessageDialog::new()
                .set_title("تعريب 358/2 Days")
                .set_description(format!("تعذر فتح النافذة. يحتاج البرنامج إلى {}.\n{e}", if cfg!(windows) { "Microsoft Edge WebView2" } else { "webkit2gtk 4.1" }))
                .show();
            return;
        }
    };
    window.set_visible(true);

    events.run(move |event, _, flow| {
        *flow = ControlFlow::Wait;
        match event {
            Event::UserEvent(Ask::Page(v)) => drop(view.evaluate_script(&format!("fromApp({v})"))),
            Event::UserEvent(Ask::Drag) => drop(window.drag_window()),
            Event::UserEvent(Ask::Minimize) => window.set_minimized(true),
            Event::UserEvent(Ask::Browse(from)) => {
                let mut dialog = rfd::FileDialog::new().set_title("اختر مجلد اللعبة").set_parent(&window);
                if Path::new(&from).is_dir() {
                    dialog = dialog.set_directory(from);
                }
                if let Some(dir) = dialog.pick_folder() {
                    let _ = out.send_event(Ask::Page(look(&dir.display().to_string())));
                }
            }
            Event::UserEvent(Ask::Close) | Event::WindowEvent { event: WindowEvent::CloseRequested, .. } if !WORKING.load(SeqCst) => {
                *flow = ControlFlow::Exit
            }
            _ => {}
        }
    });
}

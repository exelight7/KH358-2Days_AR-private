//! Puts the package (payload/, made by tools/build_app.py) inside the program, so it is a single file.
//! Built without it, the program looks for a payload folder beside itself.
use std::{env, fs, path::Path};

fn walk(dir: &Path, root: &Path, out: &mut String) {
    for e in fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path()) {
        if e.is_dir() {
            walk(&e, root, out);
        } else {
            let rel = e.strip_prefix(root).unwrap().to_str().unwrap().replace('\\', "/");
            *out += &format!("({rel:?}, include_bytes!({:?})),\n", e.to_str().unwrap());
        }
    }
}

fn main() {
    let root = Path::new(&env::var("CARGO_MANIFEST_DIR").unwrap()).join("payload");
    println!("cargo::rerun-if-changed=payload");
    println!("cargo::rerun-if-changed=ui");
    println!("cargo::rerun-if-changed=icon.ico");
    let mut list = String::new();
    walk(&root, &root, &mut list);
    fs::write(Path::new(&env::var("OUT_DIR").unwrap()).join("pack.rs"), format!("static PACK: &[(&str, &[u8])] = &[\n{list}];\n")).unwrap();
    #[cfg(windows)]
    winresource::WindowsResource::new().set_icon("icon.ico").set("ProductName", "تعريب 358/2 Days").set("FileDescription", "تعريب 358/2 Days").compile().unwrap();
}

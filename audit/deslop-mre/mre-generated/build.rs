// build script: writes $OUT_DIR/gen.rs, which lib.rs includes
use std::{env, fs, path::Path};
fn shared() -> u32 { 1 }
fn main() {
    let out = Path::new(&env::var("OUT_DIR").unwrap()).join("gen.rs");
    fs::write(out, "pub fn from_out_dir() -> u32 { crate::ast::helper() }\n").unwrap();
    let _ = shared();
}

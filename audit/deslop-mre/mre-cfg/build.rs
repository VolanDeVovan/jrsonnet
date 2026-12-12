fn main() { println!("cargo:rustc-check-cfg=cfg(has_fast)"); println!("cargo:rustc-cfg=has_fast"); }

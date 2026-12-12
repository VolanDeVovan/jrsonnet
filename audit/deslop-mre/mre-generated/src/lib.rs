pub mod ast;
pub mod common;
pub mod generated;
pub mod outdir {
    include!(concat!(env!("OUT_DIR"), "/gen.rs"));
}
pub fn shared() -> u32 { 2 }

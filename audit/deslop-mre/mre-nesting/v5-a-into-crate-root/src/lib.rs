pub mod b;
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::b::pong(n - 1) } }

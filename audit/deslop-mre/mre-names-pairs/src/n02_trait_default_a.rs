use crate::n02_trait_default_b::Pong;
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::mk02().pong(n - 1) } }

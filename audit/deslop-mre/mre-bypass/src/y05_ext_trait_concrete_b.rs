use crate::y05_ext_trait_concrete_a::{ping, PongExt, Token};
impl PongExt for Token { fn pong(&self, n: u32) -> u32 { ping(self, n) + 1 } }

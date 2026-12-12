pub struct Token;
pub trait PongExt { fn pong(&self, n: u32) -> u32; }
pub fn ping(t: &Token, n: u32) -> u32 { if n == 0 { 0 } else { t.pong(n - 1) } }

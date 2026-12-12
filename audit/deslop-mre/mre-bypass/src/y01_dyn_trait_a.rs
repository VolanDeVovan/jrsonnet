pub trait Pong { fn pong(&self, n: u32) -> u32; }
pub fn ping(p: &dyn Pong, n: u32) -> u32 { if n == 0 { 0 } else { p.pong(n - 1) } }

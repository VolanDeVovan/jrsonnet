pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::with01(|b| b.pong(n - 1)) } }

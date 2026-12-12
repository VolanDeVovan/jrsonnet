pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { self::pong(n - 1) } }
pub fn pong(n: u32) -> u32 { self::ping(n) + 1 }

pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { std::convert::identity(crate::mk05()).pong(n - 1) } }

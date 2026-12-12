pub fn ping(cb: fn(u32) -> u32, n: u32) -> u32 { if n == 0 { 0 } else { cb(n - 1) } }

pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::n00_control_b::pong(n - 1) } }

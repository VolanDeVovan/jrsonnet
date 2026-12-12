macro_rules! call_pong { ($n:expr) => { $crate::m01_macro_rules_body_b::pong($n) }; }
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { call_pong!(n - 1) } }

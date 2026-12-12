macro_rules! call { ($f:path => $n:expr) => { $f($n) }; }
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { call!(crate::m03_macro_args_dsl_b::pong => n - 1) } }

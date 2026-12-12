macro_rules! id { ($e:expr) => { $e }; }
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { id!(crate::m02_macro_args_expr_b::pong(n - 1)) } }

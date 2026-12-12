pub fn pong(n: u32) -> u32 { crate::y04_boxed_closure_a::ping(&|k| pong(k), n) + 1 }

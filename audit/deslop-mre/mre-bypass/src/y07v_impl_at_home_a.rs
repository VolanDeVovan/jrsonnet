pub struct A;
impl A { pub fn ping(&self, b: &crate::y07v_impl_at_home_b::B, n: u32) -> u32 { if n == 0 { 0 } else { b.pong(self, n - 1) } } }

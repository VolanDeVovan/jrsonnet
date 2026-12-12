pub struct A;
impl A { pub fn ping(&self, b: &crate::y07h_impl_elsewhere_b::B, n: u32) -> u32 { if n == 0 { 0 } else { b.pong(self, n - 1) } } }
impl crate::y07h_impl_elsewhere_b::B { pub fn pong(&self, a: &A, n: u32) -> u32 { a.ping(self, n) + 1 } }

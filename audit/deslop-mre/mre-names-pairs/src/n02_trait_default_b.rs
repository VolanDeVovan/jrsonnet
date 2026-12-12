pub struct B;
pub trait Pong { fn pong(&self, n: u32) -> u32 { crate::n02_trait_default_a::ping(n) + 1 } }
impl Pong for B {}

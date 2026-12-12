pub struct B;
impl crate::y01_dyn_trait_a::Pong for B { fn pong(&self, n: u32) -> u32 { crate::y01_dyn_trait_a::ping(self, n) + 1 } }

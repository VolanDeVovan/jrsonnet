pub struct B;
impl crate::y02_generic_param_a::Pong for B { fn pong(&self, n: u32) -> u32 { crate::y02_generic_param_a::ping(self, n) + 1 } }

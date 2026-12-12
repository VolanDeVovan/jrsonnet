pub struct B;
impl a::Pong for B { fn pong(&self, n: u32) -> u32 { a::ping(self, n) + 1 } }

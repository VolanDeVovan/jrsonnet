pub struct Circle(pub f64);
impl crate::f04_api::Shape for Circle { fn area(&self) -> f64 { 3.14 * self.0 * self.0 } }

pub struct Square(pub f64);
impl crate::f04_api::Shape for Square { fn area(&self) -> f64 { self.0 * self.0 } }

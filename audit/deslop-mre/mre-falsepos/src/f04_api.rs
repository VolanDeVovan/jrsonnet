pub trait Shape { fn area(&self) -> f64; }
pub fn total(xs: &[&dyn Shape]) -> f64 { xs.iter().map(|x| x.area()).sum() }

use crate::f05_b::B;
pub struct A { pub cached: Option<B> }
impl From<&A> for B { fn from(_: &A) -> B { B } }

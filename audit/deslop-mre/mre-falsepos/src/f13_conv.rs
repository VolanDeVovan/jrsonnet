use crate::{f13_a::A, f13_b::B};
impl From<A> for B { fn from(a: A) -> B { B(a.0) } }
impl From<B> for A { fn from(b: B) -> A { A(b.0) } }

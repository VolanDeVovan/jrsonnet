use std::collections::HashMap;

pub struct S;
impl S {
    pub const K: u32 = 1;
    pub fn new() -> S { S }
    pub fn m(&self) -> u32 { 1 }
}
impl Default for S { fn default() -> S { S } }
pub trait T {
    const C: u32 = 7;
    type Out;
    fn tm(&self) -> u32;
    fn dm(&self) -> u32 { 2 }
    fn sm() -> u32 where Self: Sized { 3 }
}
impl T for S {
    type Out = u8;
    fn tm(&self) -> u32 { 4 }
}
pub trait D { fn dmeth(&self) -> u32; }
impl D for S { fn dmeth(&self) -> u32 { 9 } }
pub struct Other;
impl Other {
    pub fn new() -> Other { Other }
    pub fn m(&self) -> u32 { 100 }
    pub fn len(&self) -> usize { 0 }
}
impl Default for Other { fn default() -> Other { Other } }
pub type Alias = S;
pub const LIMIT: u32 = 5;
pub static mut COUNTER: u32 = 0;
pub fn free() -> u32 { 6 }
pub fn mk() -> S { S }
pub fn mk_vec() -> Vec<S> { vec![S] }
pub fn maybe() -> Option<S> { Some(S) }
pub fn pair() -> (S, Other) { (S, Other) }
pub fn opaque() -> impl T { S }
pub fn generic<X: Default>() -> X { X::default() }
pub fn with(f: impl Fn(&S) -> u32) -> u32 { f(&S) }
pub fn map_of() -> HashMap<u32, Other> { HashMap::new() }
pub struct Wrap { pub inner: S }
impl Wrap {
    pub fn get(&self) -> &S { &self.inner }
    pub fn other(&self) -> Other { Other }
}
pub enum E { A, B(S), C { s: S } }
pub struct MyBox<X>(pub X);
impl<X> std::ops::Deref for MyBox<X> { type Target = X; fn deref(&self) -> &X { &self.0 } }

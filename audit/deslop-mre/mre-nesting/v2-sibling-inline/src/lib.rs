pub mod a {
    pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::b::pong(n - 1) } }
}
pub mod b {
    pub fn pong(n: u32) -> u32 { crate::a::ping(n) + 1 }
}

pub fn pong(n: u32) -> u32 { crate::n04_match_arm_ident_a::ping(n) + 1 }
pub const PONG: fn(u32) -> u32 = pong;

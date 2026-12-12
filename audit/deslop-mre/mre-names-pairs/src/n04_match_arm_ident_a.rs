use crate::n04_match_arm_ident_b::PONG;
pub fn ping(n: u32) -> u32 { let f = match n { 0 => return 0, _ => PONG }; f(n - 1) }

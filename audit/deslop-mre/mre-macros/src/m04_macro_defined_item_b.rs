macro_rules! make { ($name:ident) => { pub fn $name(n: u32) -> u32 { crate::m04_macro_defined_item_a::ping(n) + 1 } }; }
make!(pong);

pub trait Ext { fn twice(&self) -> u32; }
impl Ext for u32 { fn twice(&self) -> u32 { let _ = crate::r08_a::Anchor; self * 2 } }

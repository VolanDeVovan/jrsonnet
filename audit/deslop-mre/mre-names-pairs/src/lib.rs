#![allow(unused, non_camel_case_types)]
pub mod n00_control_a;
pub mod n00_control_b;
pub mod n01_closure_param_a;
pub mod n01_closure_param_b;
pub mod n02_trait_default_a;
pub mod n02_trait_default_b;
pub mod n03_alias_assoc_a;
pub mod n03_alias_assoc_b;
pub mod n04_match_arm_ident_a;
pub mod n04_match_arm_ident_b;
pub mod n05_identity_a;
pub mod n05_identity_b;
pub mod n06_struct_pattern_a;
pub mod n06_struct_pattern_b;
pub mod n07_false_holder_peel_a;
pub mod n07_false_holder_peel_b;
pub mod n08_false_shadow_a;
pub mod n08_false_shadow_b;
pub mod n09_impl_header_a;
pub mod n09_impl_header_b;

pub fn with01<R>(f: impl FnOnce(&n01_closure_param_b::B) -> R) -> R { f(&n01_closure_param_b::B) }
pub fn mk02() -> n02_trait_default_b::B { n02_trait_default_b::B }
pub type Alias03 = n03_alias_assoc_b::B;
pub fn mk05() -> n05_identity_b::B { n05_identity_b::B }
pub struct Holder06 { pub b: n06_struct_pattern_b::B }
pub fn holder06() -> Holder06 { Holder06 { b: n06_struct_pattern_b::B } }
pub fn map07() -> std::collections::HashMap<u32, n07_false_holder_peel_b::B> { Default::default() }
pub fn mk08() -> n08_false_shadow_b::B { n08_false_shadow_b::B }

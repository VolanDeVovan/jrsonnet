#![allow(unused)]
// g1: mutually exclusive backends behind one name (as jrsonnet-gc's `Backend`)
pub mod g1_backend;
pub mod g1_user;
// g2: #[cfg(test)] item
pub mod g2_a; pub mod g2_b;
// g3: #[cfg(any(test, feature = "extra"))] item: not in a normal default build
pub mod g3_a; pub mod g3_b;
// g4: a cfg the build script sets (cargo:rustc-cfg=has_fast): always on in a real build
pub mod g4_a; pub mod g4_b;
// g5: cfg_attr(path)
#[cfg_attr(feature = "alt", path = "g5_alt.rs")]
pub mod g5_impl;
pub mod g5_user;
// g6: #[cfg(not(test))] item
pub mod g6_a; pub mod g6_b;

#![allow(unused, non_camel_case_types)]
pub mod y00_control_a;
pub mod y00_control_b;
pub mod y06_forwarder_a;
pub mod y06_forwarder_b;
pub mod y01_dyn_trait_a;
pub mod y01_dyn_trait_b;
pub mod y02_generic_param_a;
pub mod y02_generic_param_b;
pub mod y03_fn_pointer_a;
pub mod y03_fn_pointer_b;
pub mod y04_boxed_closure_a;
pub mod y04_boxed_closure_b;
pub mod y05_ext_trait_concrete_a;
pub mod y05_ext_trait_concrete_b;
pub mod y07v_impl_at_home_a;
pub mod y07v_impl_at_home_b;
pub mod y07h_impl_elsewhere_a;
pub mod y07h_impl_elsewhere_b;
pub mod y08v_fields_a;
pub mod y08v_fields_b;
pub mod y08h_bare_alias_a;
pub mod y08h_bare_alias_b;

// y10: the same ping/pong, one module named like test code (it is NOT #[cfg(test)])
pub mod y10_a;
pub mod y10_b_tests;
// y11: the same, one module under a cfg that only the build script sets -> see mre-cfg g4

#![allow(unused, non_camel_case_types)]
pub mod m00_control_a;
pub mod m00_control_b;
pub mod m01_macro_rules_body_a;
pub mod m01_macro_rules_body_b;
pub mod m02_macro_args_expr_a;
pub mod m02_macro_args_expr_b;
pub mod m03_macro_args_dsl_a;
pub mod m03_macro_args_dsl_b;
pub mod m04_macro_defined_item_a;
pub mod m04_macro_defined_item_b;
pub mod m05_include_a;
pub mod m05_include_b;
pub mod m08_item_macro_args_a;
pub mod m08_item_macro_args_b;

macro_rules! items { ($($i:item)*) => { $($i)* }; }
items! {
    pub mod m06_mod_in_macro_a;
    pub mod m06_mod_in_macro_b;
}

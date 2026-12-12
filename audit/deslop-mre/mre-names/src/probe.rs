use crate::defs::{self, free, Alias, Other, Wrap, D, E, LIMIT, S, T};

fn apply(f: fn() -> u32) -> u32 { f() }

pub fn p01_typed_param(x: &S) -> u32 { x.m() }
pub fn p02_inferred_ctor() -> u32 { let x = S::new(); x.m() }
pub fn p03_inferred_fn_ret() -> u32 { let x = defs::mk(); x.m() }
pub fn p04_chain() -> u32 { defs::mk().m() }
pub fn p05_closure_param() -> u32 { defs::with(|s| s.m()) }
pub fn p06_for_var() -> u32 { let mut n = 0; for s in defs::mk_vec() { n += s.m(); } n }
pub fn p07_iter_map() -> u32 { defs::mk_vec().iter().map(|s| s.m()).sum() }
pub fn p08_trait_method_concrete(x: &S) -> u32 { x.tm() }
pub fn p09_trait_default_method(x: &S) -> u32 { x.dm() }
pub fn p10_generic_bound<X: T>(x: &X) -> u32 { x.tm() }
pub fn p11_generic_where<X>(x: &X) -> u32 where X: T { x.tm() + X::sm() + X::C }
pub fn p12_dyn(x: &dyn D) -> u32 { x.dmeth() }
pub fn p13_impl_trait(x: &impl T) -> u32 { x.tm() }
pub fn p14_ufcs(x: &S) -> u32 { T::tm(x) + <S as T>::tm(x) + <S as T>::C + S::K }
pub fn p15_assoc_type() -> <S as T>::Out { 0 }
pub fn p16_field_chain(w: &Wrap) -> u32 { w.inner.m() + w.get().m() }
pub fn p17_alias() -> u32 { let x: Alias = Alias::new(); x.m() }
pub fn p18_match_arm_const(n: u32) -> u32 { match n { 0 => LIMIT, _ => 1 } }
pub fn p19_closure_body_ident() -> u32 { let f = || LIMIT; f() }
pub fn p20_fn_as_value() -> u32 { let f = free; f() + apply(free) }
pub fn p21_enum_variant(e: &E) -> u32 { match e { E::A => 1, E::B(x) => x.m(), E::C { s } => s.m() } }
pub fn p22_struct_lit() -> Wrap { Wrap { inner: S::new() } }
pub fn p23_other_same_name(o: &Other) -> u32 { o.m() }
pub fn p24_unknown_recv() -> u32 { let x = Some(S::new()).unwrap(); x.m() }
pub fn p25_shadow() -> u32 { let x = defs::Other::new(); { let x = defs::mk(); let _ = x.m(); } x.m() }
pub fn p26_option_param(x: Option<&S>) -> u32 { x.map(|s| s.m()).unwrap_or(0) }
pub fn p27_generic_named_like_type<Other: Default>() -> Other { Other::default() }
pub struct Local;
impl Local {
    const K2: u32 = 2;
    fn b(&self) -> u32 { 1 }
    fn c() -> u32 { 1 }
    pub fn p28_self(&self) -> u32 { Self::K2 + self.b() + Self::c() }
}
pub fn p29_macro_args(x: &S) -> String { format!("{} {}", x.m(), defs::free()) }
pub fn p30_turbofish() -> u32 { defs::generic::<S>().m() }
pub fn p31_holder_peel() -> usize { let m = defs::map_of(); m.len() }
pub fn p32_tuple() -> u32 { let (a, _b) = defs::pair(); a.m() }
pub fn p33_if_let() -> u32 { if let Some(s) = defs::maybe() { s.m() } else { 0 } }
pub fn p34_method_ret_chain(w: &Wrap) -> u32 { w.other().m() }
pub fn p35_assoc_const_generic<X: T>() -> u32 { <X as T>::C }
pub fn p36_static() -> u32 { unsafe { defs::COUNTER } }
pub fn p37_opaque_ret() -> u32 { let x = defs::opaque(); x.tm() }
pub fn p38_return_ident() -> fn() -> u32 { free }
pub fn p39_custom_deref_wrapper(x: &defs::MyBox<S>) -> u32 { x.m() }
pub fn p40_let_else() -> u32 { let Some(s) = defs::maybe() else { return 0 }; s.m() }
pub fn p41_method_on_field_of_self_generic<X: T>(w: &defs::MyBox<X>) -> u32 { w.0.tm() }

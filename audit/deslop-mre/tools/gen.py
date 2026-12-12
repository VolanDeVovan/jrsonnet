#!/usr/bin/env python3
"""Generates the MRE cargo projects of the deslop-please audit.

Convention of the "pair" crates: every case is two sibling modules `<case>_a` and
`<case>_b`.  `b` always depends on `a` in the plainest way (a direct call or a
type in a signature), so a real cycle exists whenever `a` really depends on `b`.
What varies is HOW `a` depends on `b`.  The linter's module-cycle / tangle
output then says which constructs it sees.
"""
import os, sys, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def write(mre, files, cargo_extra="", name=None):
    base = os.path.join(ROOT, mre)
    name = name or mre.split("/")[-1].replace("mre-", "").replace("-", "_")
    files = dict(files)
    files.setdefault(
        "Cargo.toml",
        f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n{cargo_extra}',
    )
    for path, text in files.items():
        full = os.path.join(base, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as out:
            out.write(textwrap.dedent(text).lstrip("\n"))


def pairs(cases, root=""):
    """cases: {case: (a_src, b_src)} -> files; root: extra text of lib.rs."""
    files = {}
    lib = []
    for case, (a, b) in cases.items():
        lib.append(f"pub mod {case}_a;\npub mod {case}_b;\n")
        files[f"src/{case}_a.rs"] = a.replace("@", case)
        files[f"src/{case}_b.rs"] = b.replace("@", case)
    files["src/lib.rs"] = "#![allow(unused, non_camel_case_types)]\n" + "".join(lib) + textwrap.dedent(root)
    return files


PING_DIRECT = """
pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::@_b::pong(n - 1) } }
"""
# NB: `pong` must work something out: a function that only passes its parameters on
# to another is a "forwarder" for the tangle lint, and a use of it is a use of its target.
PONG_DIRECT = """
pub fn pong(n: u32) -> u32 { crate::@_a::ping(n) + 1 }
"""
PONG_FORWARDER = """
pub fn pong(n: u32) -> u32 { crate::@_a::ping(n) }
"""
B_METHOD = """
pub struct B;
impl B { pub fn pong(&self, n: u32) -> u32 { crate::@_a::ping(n) + 1 } }
"""

# ---------------------------------------------------------------- 1. names
write("mre-names-pairs", pairs({
    "n00_control": (PING_DIRECT, PONG_DIRECT),
    # a closure parameter has no known type: `b.pong` is not resolved
    "n01_closure_param": ("""
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::with01(|b| b.pong(n - 1)) } }
        """, B_METHOD),
    # a default method of a trait is not a member of the implementing type
    "n02_trait_default": ("""
        use crate::@_b::Pong;
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::mk02().pong(n - 1) } }
        """, """
        pub struct B;
        pub trait Pong { fn pong(&self, n: u32) -> u32 { crate::@_a::ping(n) + 1 } }
        impl Pong for B {}
        """),
    # an associated function reached through a type alias
    "n03_alias_assoc": ("""
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::Alias03::pong(n - 1) } }
        """, """
        pub struct B;
        impl B { pub fn pong(n: u32) -> u32 { crate::@_a::ping(n) + 1 } }
        """),
    # a bare identifier that is the value of a match arm asks for no symbol
    "n04_match_arm_ident": ("""
        use crate::@_b::PONG;
        pub fn ping(n: u32) -> u32 { let f = match n { 0 => return 0, _ => PONG }; f(n - 1) }
        """, """
        pub fn pong(n: u32) -> u32 { crate::@_a::ping(n) + 1 }
        pub const PONG: fn(u32) -> u32 = pong;
        """),
    # a value that went through a generic std function has no known type
    "n05_identity": ("""
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { std::convert::identity(crate::mk05()).pong(n - 1) } }
        """, B_METHOD),
    # a struct pattern gives its bindings no type
    "n06_struct_pattern": ("""
        pub fn ping(n: u32) -> u32 {
            if n == 0 { return 0; }
            let crate::Holder06 { b } = crate::holder06();
            b.pong(n - 1)
        }
        """, B_METHOD),
    # FALSE EDGE: `HashMap<u32, B>` is "seen through" to B, so `map.len()` is read as `B::len`
    "n07_false_holder_peel": ("""
        pub fn count() -> usize { crate::map07().len() }
        """, """
        pub struct B;
        impl B { pub fn len(&self) -> usize { crate::@_a::count() + 1 } }
        """),
    # FALSE EDGE: locals are one flat map per function, the last binding of a name wins
    "n08_false_shadow": ("""
        pub struct Local;
        impl Local { pub fn step(&self) -> u32 { 0 } }
        pub fn ping(n: u32) -> u32 {
            let x = Local;
            { let x = crate::mk08(); drop(x); }
            x.step() + n
        }
        """, """
        pub struct B;
        impl B { pub fn step(&self) -> u32 { crate::@_a::ping(0) } }
        """),
    # the header of an `impl` block is held by no item: it counts for module-cycle, not for tangle
    "n09_impl_header": ("""
        pub struct A;
        impl crate::@_b::Tr for A {}
        """, """
        pub trait Tr { fn go(&self) -> u32 { helper(&crate::@_a::A) + 1 } }
        pub fn helper(_: &crate::@_a::A) -> u32 { 1 }
        """),
}, root="""
    pub fn with01<R>(f: impl FnOnce(&n01_closure_param_b::B) -> R) -> R { f(&n01_closure_param_b::B) }
    pub fn mk02() -> n02_trait_default_b::B { n02_trait_default_b::B }
    pub type Alias03 = n03_alias_assoc_b::B;
    pub fn mk05() -> n05_identity_b::B { n05_identity_b::B }
    pub struct Holder06 { pub b: n06_struct_pattern_b::B }
    pub fn holder06() -> Holder06 { Holder06 { b: n06_struct_pattern_b::B } }
    pub fn map07() -> std::collections::HashMap<u32, n07_false_holder_peel_b::B> { Default::default() }
    pub fn mk08() -> n08_false_shadow_b::B { n08_false_shadow_b::B }
"""))

# ---------------------------------------------------------------- 2. macros
macro_files = pairs({
    "m00_control": (PING_DIRECT, PONG_DIRECT),
    "m01_macro_rules_body": ("""
        macro_rules! call_pong { ($n:expr) => { $crate::@_b::pong($n) }; }
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { call_pong!(n - 1) } }
        """, PONG_DIRECT),
    "m02_macro_args_expr": ("""
        macro_rules! id { ($e:expr) => { $e }; }
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { id!(crate::@_b::pong(n - 1)) } }
        """, PONG_DIRECT),
    "m03_macro_args_dsl": ("""
        macro_rules! call { ($f:path => $n:expr) => { $f($n) }; }
        pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { call!(crate::@_b::pong => n - 1) } }
        """, PONG_DIRECT),
    "m04_macro_defined_item": (PING_DIRECT, """
        macro_rules! make { ($name:ident) => { pub fn $name(n: u32) -> u32 { crate::@_a::ping(n) + 1 } }; }
        make!(pong);
        """),
    "m05_include": ("""
        include!("included/m05_body.rs");
        """, PONG_DIRECT),
    # an item-level macro call: its arguments are the module's body, held by no item
    "m08_item_macro_args": ("""
        pub struct Anchor;
        thread_local! { static SLOT: std::cell::RefCell<Option<crate::@_b::B>> = std::cell::RefCell::new(None); }
        """, """
        pub struct B;
        pub fn back(_: &crate::@_a::Anchor) {}
        """),
}, root="""
    macro_rules! items { ($($i:item)*) => { $($i)* }; }
    items! {
        pub mod m06_mod_in_macro_a;
        pub mod m06_mod_in_macro_b;
    }
""")
macro_files["src/included/m05_body.rs"] = PING_DIRECT.replace("@", "m05_include")
macro_files["src/m06_mod_in_macro_a.rs"] = PING_DIRECT.replace("@", "m06_mod_in_macro")
macro_files["src/m06_mod_in_macro_b.rs"] = PONG_DIRECT.replace("@", "m06_mod_in_macro")
write("mre-macros", macro_files)

# ---------------------------------------------------------------- 3. generated code, build.rs, OUT_DIR
write("mre-generated", {
    "build.rs": """
        // build script: writes $OUT_DIR/gen.rs, which lib.rs includes
        use std::{env, fs, path::Path};
        fn shared() -> u32 { 1 }
        fn main() {
            let out = Path::new(&env::var("OUT_DIR").unwrap()).join("gen.rs");
            fs::write(out, "pub fn from_out_dir() -> u32 { crate::ast::helper() }\\n").unwrap();
            let _ = shared();
        }
        """,
    "examples/demo.rs": """
        mod common;
        fn main() { println!("{}", generated::ast::helper() + common::example_only()); }
        """,
    "examples/common/mod.rs": """
        pub fn example_only() -> u32 { 1 }
        """,
    "src/lib.rs": """
        pub mod ast;
        pub mod common;
        pub mod generated;
        pub mod outdir {
            include!(concat!(env!("OUT_DIR"), "/gen.rs"));
        }
        pub fn shared() -> u32 { 2 }
        """,
    "src/common.rs": """
        pub fn lib_common() -> u32 { crate::shared() }
        """,
    "src/ast.rs": """
        pub trait AstNode { fn kind(&self) -> crate::generated::nodes::Kind; }
        pub fn helper() -> u32 { 1 }
        """,
    "src/generated/mod.rs": """
        pub mod nodes;
        """,
    "src/generated/nodes.rs": """
        //! @generated by xtask codegen. DO NOT EDIT.
        // This is a generated file, please do not edit manually.
        #![allow(clippy::all)]
        use crate::ast::AstNode;
        #[derive(Clone, Copy)]
        pub enum Kind { Root }
        pub struct Root;
        impl AstNode for Root { fn kind(&self) -> Kind { Kind::Root } }
        """,
    ".gitattributes": "src/generated/** linguist-generated=true\n",
}, name="generated")

# ---------------------------------------------------------------- 4. re-exports, globs, aliases
reexp = {
    "src/lib.rs": """
        #![allow(unused)]
        pub mod r01_def; pub mod r01_facade; pub mod r01_user;
        pub mod r02_def; pub mod r02_facade;
        pub mod r03_a; pub mod r03_b;
        pub mod r04_a; pub mod r04_b;
        pub mod r05_a; pub mod r05_h; pub mod r05_b;
        pub mod r06_a; pub mod r06_h; pub mod r06_b;
        pub mod r07_def; pub mod r07_facade; pub mod r07_user;
        pub mod r08_a; pub mod r08_b;
        pub mod r09_def; pub mod r09_user;
        pub use r09_def::Thing as Thing09;
        """,
    # r01: user names the thing through a facade's `pub use`
    "src/r01_def.rs": "pub struct Thing;\npub fn back(_: &crate::r01_user::Anchor) {}\n",
    "src/r01_facade.rs": "pub use crate::r01_def::Thing;\n",
    "src/r01_user.rs": "pub struct Anchor;\npub fn f(_: &crate::r01_facade::Thing) {}\n",
    # r02: facade re-exports def, def uses an item DEFINED in facade: a real 2-cycle
    "src/r02_def.rs": "pub struct Thing;\npub fn uses_facade() -> u32 { crate::r02_facade::HELPER }\n",
    "src/r02_facade.rs": "pub use crate::r02_def::Thing;\npub const HELPER: u32 = 1;\n",
    # r03: glob import of a sibling's public items
    "src/r03_a.rs": "use crate::r03_b::*;\npub struct Anchor;\npub fn f() -> u32 { value() }\n",
    "src/r03_b.rs": "pub fn value() -> u32 { 1 }\npub fn back(_: &crate::r03_a::Anchor) {}\n",
    # r04: `use super::*` in a child, for a PRIVATE import of the parent
    "src/r04_a/mod.rs": "use crate::r04_b::B;\npub struct Anchor;\nmod inner;\npub use inner::f;\n",
    "src/r04_a/inner.rs": "use super::*;\npub fn f(_: &B) {}\n",
    "src/r04_b.rs": "pub struct B;\npub fn back(_: &crate::r04_a::Anchor) {}\n",
    # r05: type alias written with a path: a -> h -> b -> a
    "src/r05_a.rs": "pub struct Anchor;\npub fn f(_: &crate::r05_h::Alias) {}\n",
    "src/r05_h.rs": "pub type Alias = crate::r05_b::B;\n",
    "src/r05_b.rs": "pub struct B;\npub fn back(_: &crate::r05_a::Anchor) {}\n",
    # r06: the same, the alias written with a bare imported name
    "src/r06_a.rs": "pub struct Anchor;\npub fn f(_: &crate::r06_h::Alias) {}\n",
    "src/r06_h.rs": "use crate::r06_b::B;\npub type Alias = B;\n",
    "src/r06_b.rs": "pub struct B;\npub fn back(_: &crate::r06_a::Anchor) {}\n",
    # r07: pub(crate) use .. as ..
    "src/r07_def.rs": "pub struct Thing;\npub fn back(_: &crate::r07_user::Anchor) {}\n",
    "src/r07_facade.rs": "pub(crate) use crate::r07_def::Thing as Renamed;\n",
    "src/r07_user.rs": "pub struct Anchor;\npub fn f(_: &crate::r07_facade::Renamed) {}\n",
    # r08: an import alone (a trait imported for its methods, or an unused import)
    "src/r08_a.rs": "use crate::r08_b::Ext;\npub struct Anchor;\npub fn f() -> u32 { 1u32.twice() }\n",
    "src/r08_b.rs": "pub trait Ext { fn twice(&self) -> u32; }\nimpl Ext for u32 { fn twice(&self) -> u32 { let _ = crate::r08_a::Anchor; self * 2 } }\n",
    # r09: re-export at the crate root (as jrsonnet-rowan-parser's `crate::SyntaxKind`)
    "src/r09_def.rs": "pub struct Thing;\npub fn back(_: &crate::r09_user::Anchor) {}\n",
    "src/r09_user.rs": "pub struct Anchor;\npub fn f(_: &crate::Thing09) {}\n",
}
write("mre-reexports", reexp, name="reexp")

# ---------------------------------------------------------------- 5. cfg
write("mre-cfg", {
    "build.rs": 'fn main() { println!("cargo:rustc-check-cfg=cfg(has_fast)"); println!("cargo:rustc-cfg=has_fast"); }\n',
    "src/lib.rs": """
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
        """,
    "src/g1_backend/mod.rs": """
        #[cfg(not(feature = "alt"))]
        mod plain;
        #[cfg(not(feature = "alt"))]
        pub use plain::Plain as Backend;
        #[cfg(feature = "alt")]
        mod alt;
        #[cfg(feature = "alt")]
        pub use alt::Alt as Backend;
        """,
    "src/g1_backend/plain.rs": "pub struct Plain;\n",
    "src/g1_backend/alt.rs": "pub struct Alt;\npub fn back(_: &crate::g1_user::Anchor) {}\n",
    "src/g1_user.rs": "pub struct Anchor;\npub fn f(_: &crate::g1_backend::Backend) {}\n",
    "src/g2_a.rs": "pub struct Anchor;\n#[cfg(test)]\nfn only_test() { crate::g2_b::f(); }\n",
    "src/g2_b.rs": "pub fn f() {}\npub fn back(_: &crate::g2_a::Anchor) {}\n",
    "src/g3_a.rs": 'pub struct Anchor;\n#[cfg(any(test, feature = "extra"))]\npub fn helper() { crate::g3_b::f(); }\n',
    "src/g3_b.rs": "pub fn f() {}\npub fn back(_: &crate::g3_a::Anchor) {}\n",
    "src/g4_a.rs": "pub struct Anchor;\n#[cfg(has_fast)]\npub fn fast() { crate::g4_b::f(); }\n",
    "src/g4_b.rs": "pub fn f() {}\npub fn back(_: &crate::g4_a::Anchor) {}\n",
    "src/g5_impl.rs": "pub struct Impl;\n",
    "src/g5_alt.rs": "pub struct Impl;\npub fn back(_: &crate::g5_user::Anchor) {}\n",
    "src/g5_user.rs": "pub struct Anchor;\npub fn f(_: &crate::g5_impl::Impl) {}\n",
    "src/g6_a.rs": "pub struct Anchor;\n#[cfg(not(test))]\npub fn f() { crate::g6_b::f(); }\n",
    "src/g6_b.rs": "pub fn f() {}\npub fn back(_: &crate::g6_a::Anchor) {}\n",
}, cargo_extra='build = "build.rs"\n\n[features]\ndefault = []\nalt = []\nextra = []\n', name="cfgs")

# ---------------------------------------------------------------- 6. nesting / inline / #[path]
PING = "pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { %s::pong(n - 1) } }\n"
PONG = "pub fn pong(n: u32) -> u32 { %s::ping(n) + 1 }\n"
write("mre-nesting/v1-sibling-files", {
    "src/lib.rs": "pub mod a;\npub mod b;\n",
    "src/a.rs": PING % "crate::b",
    "src/b.rs": PONG % "crate::a",
}, name="v1")
write("mre-nesting/v2-sibling-inline", {
    "src/lib.rs": "pub mod a {\n    " + PING % "crate::b" + "}\npub mod b {\n    " + PONG % "crate::a" + "}\n",
}, name="v2")
write("mre-nesting/v3-b-inside-a", {
    "src/lib.rs": "pub mod a;\n",
    "src/a/mod.rs": "pub mod b;\n" + PING % "self::b",
    "src/a/b.rs": PONG % "super",
}, name="v3")
write("mre-nesting/v4-one-module", {
    "src/lib.rs": "pub mod a;\n",
    "src/a.rs": PING % "self" + PONG % "self",
}, name="v4")
write("mre-nesting/v5-a-into-crate-root", {
    "src/lib.rs": "pub mod b;\n" + PING % "crate::b",
    "src/b.rs": PONG % "crate",
}, name="v5")
write("mre-nesting/v6-path-attr", {
    "src/lib.rs": 'pub mod a;\n#[path = "weird/bee.rs"]\npub mod b;\n',
    "src/a.rs": PING % "crate::b",
    "src/weird/bee.rs": PONG % "crate::a",
}, name="v6")
write("mre-nesting/v7-deep", {
    "src/lib.rs": "pub mod a;\npub mod b;\n",
    "src/a/mod.rs": "pub mod x;\n",
    "src/a/x.rs": PING % "crate::b::y",
    "src/b/mod.rs": "pub mod y;\n",
    "src/b/y.rs": PONG % "crate::a::x",
}, name="v7")
# a cycle of modules that is no cycle of things: a::run -> b::step, b::other -> a::helper
write("mre-nesting/v8a-module-only-siblings", {
    "src/lib.rs": "pub mod a;\npub mod b;\n",
    "src/a.rs": "pub fn run() -> u32 { crate::b::step() }\npub fn helper() -> u32 { 1 }\n",
    "src/b.rs": "pub fn step() -> u32 { 2 }\npub fn other() -> u32 { crate::a::helper() }\n",
}, name="v8a")
write("mre-nesting/v8b-module-only-nested", {
    "src/lib.rs": "pub mod a;\n",
    "src/a/mod.rs": "pub mod b;\npub fn run() -> u32 { self::b::step() }\npub fn helper() -> u32 { 1 }\n",
    "src/a/b.rs": "pub fn step() -> u32 { 2 }\npub fn other() -> u32 { super::helper() }\n",
}, name="v8b")

# ---------------------------------------------------------------- 7. bypasses
write("mre-bypass", pairs({
    "y00_control": (PING_DIRECT, PONG_DIRECT),
    # `pong` only passes its parameter on: a forwarder
    "y06_forwarder": (PING_DIRECT, PONG_FORWARDER),
    "y01_dyn_trait": ("""
        pub trait Pong { fn pong(&self, n: u32) -> u32; }
        pub fn ping(p: &dyn Pong, n: u32) -> u32 { if n == 0 { 0 } else { p.pong(n - 1) } }
        """, """
        pub struct B;
        impl crate::@_a::Pong for B { fn pong(&self, n: u32) -> u32 { crate::@_a::ping(self, n) + 1 } }
        """),
    "y02_generic_param": ("""
        pub trait Pong { fn pong(&self, n: u32) -> u32; }
        pub fn ping<P: Pong>(p: &P, n: u32) -> u32 { if n == 0 { 0 } else { p.pong(n - 1) } }
        """, """
        pub struct B;
        impl crate::@_a::Pong for B { fn pong(&self, n: u32) -> u32 { crate::@_a::ping(self, n) + 1 } }
        """),
    "y03_fn_pointer": ("""
        pub fn ping(cb: fn(u32) -> u32, n: u32) -> u32 { if n == 0 { 0 } else { cb(n - 1) } }
        """, """
        pub fn pong(n: u32) -> u32 { crate::@_a::ping(pong, n) + 1 }
        """),
    "y04_boxed_closure": ("""
        pub fn ping(cb: &dyn Fn(u32) -> u32, n: u32) -> u32 { if n == 0 { 0 } else { cb(n - 1) } }
        """, """
        pub fn pong(n: u32) -> u32 { crate::@_a::ping(&|k| pong(k), n) + 1 }
        """),
    # extension trait declared in a, implemented in b for a's own concrete type
    "y05_ext_trait_concrete": ("""
        pub struct Token;
        pub trait PongExt { fn pong(&self, n: u32) -> u32; }
        pub fn ping(t: &Token, n: u32) -> u32 { if n == 0 { 0 } else { t.pong(n - 1) } }
        """, """
        use crate::@_a::{ping, PongExt, Token};
        impl PongExt for Token { fn pong(&self, n: u32) -> u32 { ping(self, n) + 1 } }
        """),
    # two types that call each other, each impl in its own module: visible
    "y07v_impl_at_home": ("""
        pub struct A;
        impl A { pub fn ping(&self, b: &crate::@_b::B, n: u32) -> u32 { if n == 0 { 0 } else { b.pong(self, n - 1) } } }
        """, """
        pub struct B;
        impl B { pub fn pong(&self, a: &crate::@_a::A, n: u32) -> u32 { a.ping(self, n) + 1 } }
        """),
    # the same, `impl B` written in module a
    "y07h_impl_elsewhere": ("""
        pub struct A;
        impl A { pub fn ping(&self, b: &crate::@_b::B, n: u32) -> u32 { if n == 0 { 0 } else { b.pong(self, n - 1) } } }
        impl crate::@_b::B { pub fn pong(&self, a: &A, n: u32) -> u32 { a.ping(self, n) + 1 } }
        """, """
        pub struct B;
        """),
    # two types that hold each other: visible
    "y08v_fields": ("""
        pub struct A { pub b: Option<Box<crate::@_b::B>> }
        """, """
        use crate::@_a::A;
        pub struct B { pub a: Option<Box<A>> }
        """),
    # the same through a private alias written with a bare name
    "y08h_bare_alias": ("""
        pub struct A { pub b: Option<Box<crate::@_b::B>> }
        """, """
        use crate::@_a::A;
        type AA = A;
        pub struct B { pub a: Option<Box<AA>> }
        """),
}, root="""
    // y10: the same ping/pong, one module named like test code (it is NOT #[cfg(test)])
    pub mod y10_a;
    pub mod y10_b_tests;
    // y11: the same, one module under a cfg that only the build script sets -> see mre-cfg g4
"""))
for path, text in {
    "src/y10_a.rs": "pub fn ping(n: u32) -> u32 { if n == 0 { 0 } else { crate::y10_b_tests::pong(n - 1) } }\n",
    "src/y10_b_tests.rs": "pub fn pong(n: u32) -> u32 { crate::y10_a::ping(n) + 1 }\n",
}.items():
    with open(os.path.join(ROOT, "mre-bypass", path), "w") as out:
        out.write(text)

# ---------------------------------------------------------------- 8. false positives
def ast(n):
    names = ["Bin", "Un", "Call", "If", "Let", "Idx", "Lam", "Seq", "Loop"][: n - 1]
    out = "pub enum Expr { Lit(u32), " + ", ".join(f"{x}(Box<{x}>)" for x in names) + " }\n"
    out += "".join(f"pub struct {x} {{ pub inner: Expr }}\n" for x in names)
    return out

def descent(n):
    names = [f"parse_{x}" for x in ["expr", "term", "factor", "unary", "call", "index", "primary", "block", "stmt"][:n]]
    out = ""
    for i, name in enumerate(names):
        nxt = names[(i + 1) % n]
        out += f"pub fn {name}(depth: u32) -> u32 {{ if depth == 0 {{ 0 }} else {{ {nxt}(depth - 1) }} }}\n"
    return out

write("mre-falsepos", {
    "src/lib.rs": """
        #![allow(unused)]
        pub mod f01_ast8;
        pub mod f02_ast7;
        pub mod f03_descent8;
        pub mod f03_descent7;
        pub mod f04_api; pub mod f04_circle; pub mod f04_square;
        pub mod f05_a; pub mod f05_b;
        pub mod f06_a; pub mod f06_fmt;
        pub mod f07_a; pub mod f07_b;
        pub mod f08_a; pub mod f08_b;
        pub mod f13_a; pub mod f13_b; pub mod f13_conv;
        """,
    "src/f01_ast8.rs": ast(8),
    "src/f02_ast7.rs": ast(7),
    "src/f03_descent8.rs": descent(8),
    "src/f03_descent7.rs": descent(7),
    "src/f04_api.rs": "pub trait Shape { fn area(&self) -> f64; }\npub fn total(xs: &[&dyn Shape]) -> f64 { xs.iter().map(|x| x.area()).sum() }\n",
    "src/f04_circle.rs": "pub struct Circle(pub f64);\nimpl crate::f04_api::Shape for Circle { fn area(&self) -> f64 { 3.14 * self.0 * self.0 } }\n",
    "src/f04_square.rs": "pub struct Square(pub f64);\nimpl crate::f04_api::Shape for Square { fn area(&self) -> f64 { self.0 * self.0 } }\n",
    # f05: module graph is acyclic (a -> b only); the From impl for B is written in a
    "src/f05_a.rs": "use crate::f05_b::B;\npub struct A { pub cached: Option<B> }\nimpl From<&A> for B { fn from(_: &A) -> B { B } }\n",
    "src/f05_b.rs": "pub struct B;\n",
    # f06: Display impl calls a formatter in a sibling that takes the type: a real cycle
    "src/f06_a.rs": "pub struct A(pub u32);\nimpl std::fmt::Display for A {\n    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str(&crate::f06_fmt::render(self)) }\n}\n",
    "src/f06_fmt.rs": "pub fn render(a: &crate::f06_a::A) -> String { a.0.to_string() }\n",
    # f07: the only mention of b in a is in doc comments / a doctest
    "src/f07_a.rs": "/// See [`crate::f07_b::thing`] and [`crate::f07_b`].\n///\n/// ```\n/// falsepos::f07_b::thing();\n/// ```\npub struct Anchor;\n",
    "src/f07_b.rs": "pub fn thing() {}\npub fn back(_: &crate::f07_a::Anchor) {}\n",
    # f08: the only use of b in a is a constant
    "src/f08_a.rs": "pub struct Anchor;\npub fn f() -> u32 { crate::f08_b::LIMIT + 1 }\n",
    "src/f08_b.rs": "pub const LIMIT: u32 = 3;\npub fn back(_: &crate::f08_a::Anchor) {}\n",
    # f13: a and b know nothing of each other; a third module holds both conversions
    "src/f13_a.rs": "pub struct A(pub u32);\n",
    "src/f13_b.rs": "pub struct B(pub u32);\n",
    "src/f13_conv.rs": "use crate::{f13_a::A, f13_b::B};\nimpl From<A> for B { fn from(a: A) -> B { B(a.0) } }\nimpl From<B> for A { fn from(b: B) -> A { A(b.0) } }\n",
})

# ---------------------------------------------------------------- 9. report
write("mre-report", {
    "src/lib.rs": "pub mod a;\npub mod b;\npub mod c;\npub mod d;\n",
    # ties: a->b (1 item), b->c (1), c->a (1), c->d (1), d->c (2), b->a (3)
    "src/a.rs": "pub struct A1;\npub struct A2;\npub struct A3;\npub fn fa(_: &crate::b::B1) {}\n",
    "src/b.rs": "use crate::a::{A1, A2, A3};\npub struct B1;\npub fn fb(_: &crate::c::C1) {}\npub fn fb2(_: &A1, _: &A2, _: &A3) {}\n",
    "src/c.rs": "pub struct C1;\npub fn fc(_: &crate::a::A1) {}\npub fn fc2(_: &crate::d::D1) {}\n",
    "src/d.rs": "pub struct D1;\npub fn fd(_: &crate::c::C1) -> u32 { crate::c::fc2 as usize as u32 }\n",
})
print("generated")

# ---------------------------------------------------------------- 7b. the cycle split over two crates
# Cargo forbids a -> b -> a between crates, so a direct cycle cannot be moved as is:
# it has to go through a trait (as y02) or through a dev-dependency (tests only).
ws = "mre-bypass-crates"
write(ws, {
    "Cargo.toml": '[workspace]\nmembers = ["a", "b"]\nresolver = "2"\n',
    "a/Cargo.toml": '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n\n[dev-dependencies]\nb = { path = "../b" }\n',
    "a/src/lib.rs": "pub trait Pong { fn pong(&self, n: u32) -> u32; }\npub fn ping<P: Pong>(p: &P, n: u32) -> u32 { if n == 0 { 0 } else { p.pong(n - 1) } }\n",
    "a/tests/it.rs": "#[test]\nfn round() { assert_eq!(a::ping(&b::B, 3), 2); }\n",
    "b/Cargo.toml": '[package]\nname = "b"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\na = { path = "../a" }\n',
    "b/src/lib.rs": "pub struct B;\nimpl a::Pong for B { fn pong(&self, n: u32) -> u32 { a::ping(self, n) + 1 } }\n",
})

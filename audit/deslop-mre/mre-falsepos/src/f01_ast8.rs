pub enum Expr { Lit(u32), Bin(Box<Bin>), Un(Box<Un>), Call(Box<Call>), If(Box<If>), Let(Box<Let>), Idx(Box<Idx>), Lam(Box<Lam>) }
pub struct Bin { pub inner: Expr }
pub struct Un { pub inner: Expr }
pub struct Call { pub inner: Expr }
pub struct If { pub inner: Expr }
pub struct Let { pub inner: Expr }
pub struct Idx { pub inner: Expr }
pub struct Lam { pub inner: Expr }

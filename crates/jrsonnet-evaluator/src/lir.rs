//! Lowered IR (LIR): the representation the evaluator executes.
//!
//! This module defines the lowered IR (object shapes embedded into it live in [`crate::obj`]):
//!
//! - the container: [`Code`] (expression arena of one source file), [`ExprId`] (index into it),
//!   [`Lir`]/[`HeapLir`] (GC projections into a `Code`);
//! - the nodes: [`LExpr`] and everything reachable from it (`L*` types), with named locals already resolved
//!   to slots ([`LSlot`], [`LocalSlot`], [`CaptureSlot`]) and every closure annotated by its [`ClosureShape`];
//! - [`LocalId`]: the frame-independent numbering of locals, which the producer resolves into slots;
//! - [`LVisitor`]: a walk over slot references of an already built expression.
//!
//! LIR is produced from the AST by [`crate::analyze`]; nothing here names an item of the analysis pass.

use std::{
	cell::Cell,
	fmt::{self, Debug},
	num::NonZeroU32,
	ops::Deref,
	ptr::NonNull,
};

use jrsonnet_gc::{HeapProj, IStr, Leaf, Local, Proj};
use jrsonnet_ir::{
	BinaryOpType, ImportKind, NumValue, Source, SourceSpan, UnaryOpType, Visibility,
	function::FunctionSignature,
};
use smallvec::SmallVec;

use crate::obj::ObjShape;

#[derive(Clone, Copy, PartialEq, Eq, Hash, Leaf)]
pub struct ExprId(NonZeroU32);

impl ExprId {
	fn idx(self) -> usize {
		self.0.get() as usize
	}
}

#[derive(Clone, Leaf)]
pub struct Spanned<T> {
	pub value: T,
	pub span: SourceSpan,
}

impl<T> Spanned<T> {
	pub fn new(value: T, span: SourceSpan) -> Self {
		Self { value, span }
	}
}

impl<T> Deref for Spanned<T> {
	type Target = T;
	fn deref(&self) -> &T {
		&self.value
	}
}

impl<T: Debug> Debug for Spanned<T> {
	fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
		if f.alternate() {
			write!(f, "{:#?}", self.value)?;
		} else {
			write!(f, "{:?}", self.value)?;
		}
		write!(f, " from {:?}", self.span)
	}
}

#[derive(Leaf)]
#[leaf(non_moving)]
pub struct Code {
	source: Source,
	exprs: Box<[LExpr]>,
}

impl Code {
	pub(crate) fn new(source: Source, exprs: Vec<LExpr>) -> Self {
		Self {
			source,
			exprs: exprs.into_boxed_slice(),
		}
	}

	pub fn source(&self) -> &Source {
		&self.source
	}

	pub fn expr(&self, id: ExprId) -> &LExpr {
		&self.exprs[id.idx()]
	}

	pub fn root(&self) -> &LExpr {
		&self.exprs[0]
	}

	pub fn debug_root(&self) -> impl Debug + '_ {
		DebugExpr(self)
	}
}

impl Debug for Code {
	fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
		f.debug_struct("Code")
			.field("source", &self.source)
			.field("exprs", &self.exprs.len())
			.finish()
	}
}

pub(crate) struct CodeBuilder {
	exprs: Vec<LExpr>,
}

impl Default for CodeBuilder {
	fn default() -> Self {
		Self {
			exprs: vec![LExpr::Super],
		}
	}
}

impl CodeBuilder {
	pub(crate) fn push(&mut self, expr: LExpr) -> ExprId {
		let id = ExprId(
			u32::try_from(self.exprs.len())
				.ok()
				.and_then(NonZeroU32::new)
				.expect("too many expressions"),
		);
		self.exprs.push(expr);
		id
	}

	pub(crate) fn get(&self, id: ExprId) -> &LExpr {
		&self.exprs[id.idx()]
	}

	pub(crate) fn finish(mut self, source: Source, root: ExprId) -> Code {
		if root.idx() == self.exprs.len() - 1 {
			let root = self.exprs.pop().expect("root exists");
			self.exprs[0] = root;
		} else {
			self.exprs.swap(0, root.idx());
		}
		Code::new(source, self.exprs)
	}
}

thread_local! {
	static DEBUG_CODE: Cell<Option<NonNull<Code>>> = const { Cell::new(None) };
}

struct DebugExpr<'a>(&'a Code);

impl Debug for DebugExpr<'_> {
	fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
		let prev = DEBUG_CODE.replace(Some(NonNull::from(self.0)));
		let res = Debug::fmt(self.0.root(), f);
		DEBUG_CODE.set(prev);
		res
	}
}

fn with_debug_code<R>(f: impl FnOnce(Option<&Code>) -> R) -> R {
	let code = DEBUG_CODE.get();
	f(code.map(|c| unsafe { c.as_ref() }))
}

impl Debug for ExprId {
	fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
		with_debug_code(|code| match code {
			Some(code) => Debug::fmt(code.expr(*self), f),
			None => write!(f, "ExprId({})", self.0),
		})
	}
}

pub type Lir<'s, T = LExpr> = Proj<'s, Code, T>;
pub type HeapLir<T = LExpr> = HeapProj<Code, T>;

pub trait LirExt<'s> {
	fn code(self) -> &'s Code;
	fn expr(self, id: ExprId) -> Lir<'s>;
	fn source(self) -> &'s Source;
}

impl<'s, T: ?Sized> LirExt<'s> for Lir<'s, T> {
	fn code(self) -> &'s Code {
		Local::into_ref(self.owner())
	}

	fn expr(self, id: ExprId) -> Lir<'s> {
		Proj::new(self.owner()).project(|c| c.expr(id))
	}

	fn source(self) -> &'s Source {
		self.code().source()
	}
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Leaf)]
pub struct LocalId(pub u32);

impl LocalId {
	/// Id of the local at position `i` of the local numbering.
	pub(crate) fn from_index(i: usize) -> Self {
		Self(Self::count(i))
	}
	/// Id of the local defined `n` locals after this one.
	pub(crate) fn offset(self, n: usize) -> Self {
		Self(self.0 + Self::count(n))
	}
	pub(crate) fn idx(self) -> usize {
		self.0 as usize
	}
	pub(crate) fn defined_before(self, other: Self) -> bool {
		self.0 < other.0
	}

	/// Locals are numbered with `u32`; the limit is only checked with debug assertions enabled,
	/// otherwise the count is truncated to the low 32 bits.
	#[inline]
	fn count(n: usize) -> u32 {
		#[allow(
			clippy::cast_possible_truncation,
			reason = "locals of one file never exceed 4g"
		)]
		if cfg!(debug_assertions) {
			u32::try_from(n).expect("4g hard limit")
		} else {
			n as u32
		}
	}
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Leaf)]
pub enum LSlot {
	/// Enclosing frame locals (sibling letrec, params, etc.).
	Local(LocalSlot),
	/// Enclosing closure's capture pack.
	Capture(CaptureSlot),
}

#[derive(Debug, Leaf)]
pub struct ClosureShape {
	pub captures: Box<[LSlot]>,
	pub n_locals: u16,
}

#[derive(Debug, Clone, PartialEq, Eq, Leaf)]
pub enum TrivialVal {
	Null,
	Bool(bool),
	Num(NumValue),
	Str(IStr),
}

impl From<jrsonnet_ir::TrivialVal<'_>> for TrivialVal {
	fn from(value: jrsonnet_ir::TrivialVal<'_>) -> Self {
		match value {
			jrsonnet_ir::TrivialVal::Null => Self::Null,
			jrsonnet_ir::TrivialVal::Bool(v) => Self::Bool(v),
			jrsonnet_ir::TrivialVal::Num(v) => Self::Num(v),
			jrsonnet_ir::TrivialVal::Str(v) => Self::Str(v.into()),
		}
	}
}

#[derive(Debug, Leaf)]
pub enum LExpr {
	Slot(LSlot),
	Trivial(TrivialVal),
	Arr {
		shape: ClosureShape,
		items: Box<[ExprId]>,
	},
	ArrConst(Vec<TrivialVal>),
	ArrComp(Box<LArrComp>),
	Obj(LObjBody),
	ObjExtend(ExprId, LObjBody),
	UnaryOp(UnaryOpType, ExprId),
	BinaryOp {
		lhs: ExprId,
		op: BinaryOpType,
		rhs: ExprId,
	},
	AssertExpr {
		assert: LAssertStmt,
		rest: ExprId,
	},
	Error(SourceSpan, ExprId),
	LocalExpr(Box<LLocalExpr>),
	Import {
		kind: Spanned<ImportKind>,
		path: IStr,
	},
	Apply {
		applicable: ExprId,
		args: Box<Spanned<LArgsDesc>>,
		tailstrict: bool,
	},
	Index {
		indexable: ExprId,
		parts: Vec<LIndexPart>,
	},
	Function(Box<LFunction>),
	IdentityFunction,
	IfElse {
		cond: ExprId,
		cond_then: ExprId,
		cond_else: Option<ExprId>,
	},
	Slice(LSliceExpr),
	Super,

	/// Allows partial evaluation of broken expression tree,
	/// expressions with failed static analysis end up here
	BadLocal(&'static str),
}

#[derive(Debug, Leaf)]
pub struct LLocalExpr {
	pub frame_shape: ClosureShape,
	pub binds: Vec<LBind>,
	pub body: ExprId,
}

#[derive(Debug, Leaf)]
pub struct LFunction {
	pub name: Option<IStr>,
	pub params: Vec<LParam>,
	pub signature: FunctionSignature,

	pub body_shape: ClosureShape,
	pub body: ExprId,
}

#[derive(Debug, Leaf)]
pub struct LParam {
	pub name: Option<IStr>,
	pub destruct: LDestruct,

	pub default: Option<(ClosureShape, ExprId)>,
}

#[derive(Debug, Leaf)]
pub struct LBind {
	pub destruct: LDestruct,
	pub value_shape: ClosureShape,
	pub value: ExprId,
}

#[derive(Debug, Clone, Copy, Hash, PartialEq, Eq, Leaf)]
pub struct CaptureSlot(pub(crate) u16);
#[derive(Debug, Clone, Copy, Hash, PartialEq, Eq, Leaf)]
pub struct LocalSlot(pub(crate) u16);

#[derive(Debug, Leaf)]
pub enum LDestruct {
	Full(LocalSlot),
	#[cfg(feature = "exp-destruct")]
	Skip,
	#[cfg(feature = "exp-destruct")]
	Array {
		start: Vec<LDestruct>,
		rest: Option<LDestructRest>,
		end: Vec<LDestruct>,
	},
	#[cfg(feature = "exp-destruct")]
	Object {
		fields: Vec<LDestructField>,
		rest: Option<LDestructRest>,
	},
}

#[derive(Debug, Clone, Copy, Leaf)]
pub enum LDestructRest {
	Keep(LocalSlot),
	Drop,
}

#[derive(Debug, Leaf)]
pub struct LDestructField {
	pub name: IStr,
	pub into: Option<LDestruct>,
	pub default: Option<(ClosureShape, ExprId)>,
}

impl LDestruct {
	pub fn each_slot<F: FnMut(LocalSlot)>(&self, f: &mut F) {
		match self {
			Self::Full(s) => f(*s),
			#[cfg(feature = "exp-destruct")]
			Self::Skip => {}
			#[cfg(feature = "exp-destruct")]
			Self::Array { start, rest, end } => {
				for d in start {
					d.each_slot(f);
				}
				if let Some(LDestructRest::Keep(s)) = rest {
					f(*s);
				}
				for d in end {
					d.each_slot(f);
				}
			}
			#[cfg(feature = "exp-destruct")]
			Self::Object { fields, rest } => {
				for field in fields {
					if let Some(into) = &field.into {
						into.each_slot(f);
					} else {
						unreachable!("shorthand object destruct must store `into`");
					}
				}
				if let Some(LDestructRest::Keep(s)) = rest {
					f(*s);
				}
			}
		}
	}

	pub fn slots(&self) -> SmallVec<[LocalSlot; 1]> {
		let mut out = SmallVec::new();
		self.each_slot(&mut |s| out.push(s));
		out
	}
}

#[derive(Debug, Leaf)]
pub struct LSliceExpr {
	pub value: ExprId,
	pub start: Option<ExprId>,
	pub end: Option<ExprId>,
	pub step: Option<ExprId>,
}

#[derive(Debug, Leaf)]
pub struct LArgsDesc {
	pub unnamed: Vec<ExprId>,
	pub names: Vec<IStr>,
	pub values: Vec<ExprId>,
}

#[derive(Debug, Leaf)]
pub struct LAssertStmt {
	pub cond: Spanned<ExprId>,
	pub message: Option<ExprId>,
}

#[derive(Debug, Leaf)]
pub struct LIndexPart {
	pub span: SourceSpan,
	pub value: ExprId,
	#[cfg(feature = "exp-null-coaelse")]
	pub null_coaelse: bool,
}

#[derive(Debug, Leaf)]
pub enum LObjBody {
	MemberList(Box<LObjMembers>),
	StaticMembers(Box<LObjStaticMembers>),
	ObjComp(Box<LObjComp>),
}

#[derive(Debug, Leaf)]
pub struct LObjMembers {
	pub frame_shape: ClosureShape,
	/// If current object identity (`super`/`this`/`$`) is used, `this` should
	/// be saved to the specified local slot.
	pub this: Option<LocalSlot>,
	/// Set if dollar should also be assigned to object identity, `this` should also be set (TODO: proper type-level validation)
	pub set_dollar: bool,
	/// True iff `super` is referenced by this object's members.
	pub uses_super: bool,

	pub locals: Vec<LBind>,
	pub asserts: Option<Box<LObjAsserts>>,
	pub fields: Vec<LFieldMember>,
}

#[derive(Debug, Leaf)]
pub struct LObjStaticMembers {
	pub frame_shape: ClosureShape,
	pub this: Option<LocalSlot>,
	pub set_dollar: bool,
	pub uses_super: bool,

	pub locals: Vec<LBind>,
	pub asserts: Option<Box<LObjAsserts>>,

	pub shape: ObjShape,
	pub bindings: Vec<(ClosureShape, ExprId)>,
}

#[derive(Debug, Leaf)]
pub struct LObjComp {
	pub frame_shape: ClosureShape,
	pub this: Option<LocalSlot>,
	pub set_dollar: bool,
	pub uses_super: bool,

	pub locals: Vec<LBind>,
	pub field: LFieldMember,
	pub compspecs: Vec<LCompSpec>,
}

#[derive(Debug, Leaf)]
pub struct LFieldMember {
	pub name: LFieldName,
	pub plus: bool,
	pub visibility: Visibility,
	pub value: (ClosureShape, ExprId),
}

#[derive(Debug, Leaf)]
pub struct LClosure<T> {
	pub shape: ClosureShape,
	pub value: T,
}

#[derive(Debug, Leaf)]
pub struct LObjAsserts {
	pub shape: ClosureShape,
	pub asserts: Vec<LAssertStmt>,
}

#[derive(Debug, Leaf)]
pub enum LFieldName {
	Fixed(IStr),
	Dyn(ExprId),
}

#[derive(Debug, Leaf)]
pub struct LArrComp {
	pub value_shape: ClosureShape,
	pub value: ExprId,
	pub compspecs: Vec<LCompSpec>,
}

#[derive(Debug, Leaf)]
pub enum LCompSpec {
	If(ExprId),
	For {
		frame_shape: ClosureShape,
		destruct: LDestruct,
		over: ExprId,
		/// Is `over` does not depend on any variable introduced by an earlier for-spec in this comprehension chain
		/// Note: If true, then the `over` expression should be evaluated OUTSIDE of the compspec closure, using the
		/// outer arraycomp/objcomp context.
		loop_invariant: bool,
	},
	#[cfg(feature = "exp-object-iteration")]
	ForObj {
		frame_shape: ClosureShape,
		key: LocalSlot,
		visibility: jrsonnet_ir::Visibility,
		value: LDestruct,
		over: ExprId,
		/// Note: If true, then the `over` expression should be evaluated OUTSIDE of the compspec closure, using the
		/// outer arraycomp/objcomp context.
		loop_invariant: bool,
	},
}

/// Only useful for slot reference analysis
pub trait LVisitor: Sized {
	fn visit_lexpr(&mut self, code: &Code, e: ExprId) {
		visit_lexpr(self, code, e);
	}
	fn visit_lslot(&mut self, _slot: LSlot) {}
	fn visit_closure(&mut self, shape: &ClosureShape) {
		for &s in &*shape.captures {
			self.visit_lslot(s);
		}
	}
}

pub fn visit_lexpr<V: LVisitor>(v: &mut V, code: &Code, e: ExprId) {
	match code.expr(e) {
		LExpr::Slot(s) => v.visit_lslot(*s),
		LExpr::Trivial(_)
		| LExpr::ArrConst(_)
		| LExpr::BadLocal(_)
		| LExpr::Import { .. }
		| LExpr::IdentityFunction
		| LExpr::Super => {}
		LExpr::Arr { shape, items: _ } => v.visit_closure(shape),
		LExpr::ArrComp(c) => {
			v.visit_closure(&c.value_shape);
			for s in &c.compspecs {
				match s {
					// Outer-scope references reach closure over frame_shape
					LCompSpec::If(_e) => {}
					LCompSpec::For { frame_shape, .. } => v.visit_closure(frame_shape),
					#[cfg(feature = "exp-object-iteration")]
					LCompSpec::ForObj { frame_shape, .. } => v.visit_closure(frame_shape),
				}
			}
		}
		LExpr::Obj(b) => visit_l_obj_body(v, b),
		LExpr::ObjExtend(base, b) => {
			v.visit_lexpr(code, *base);
			visit_l_obj_body(v, b);
		}
		LExpr::UnaryOp(_op, e) => v.visit_lexpr(code, *e),
		LExpr::BinaryOp { lhs, rhs, .. } => {
			v.visit_lexpr(code, *lhs);
			v.visit_lexpr(code, *rhs);
		}
		LExpr::AssertExpr { assert, rest } => {
			v.visit_lexpr(code, assert.cond.value);
			if let Some(m) = assert.message {
				v.visit_lexpr(code, m);
			}
			v.visit_lexpr(code, *rest);
		}
		LExpr::Error(_, e) => v.visit_lexpr(code, *e),
		LExpr::LocalExpr(l) => v.visit_closure(&l.frame_shape),
		LExpr::Apply {
			applicable, args, ..
		} => {
			v.visit_lexpr(code, *applicable);
			for u in &args.value.unnamed {
				v.visit_lexpr(code, *u);
			}
			for n in &args.value.values {
				v.visit_lexpr(code, *n);
			}
		}
		LExpr::Index { indexable, parts } => {
			v.visit_lexpr(code, *indexable);
			for p in parts {
				v.visit_lexpr(code, p.value);
			}
		}
		LExpr::Function(f) => v.visit_closure(&f.body_shape),
		LExpr::IfElse {
			cond,
			cond_then,
			cond_else,
		} => {
			v.visit_lexpr(code, *cond);
			v.visit_lexpr(code, *cond_then);
			if let Some(e) = cond_else {
				v.visit_lexpr(code, *e);
			}
		}
		LExpr::Slice(s) => {
			v.visit_lexpr(code, s.value);
			if let Some(e) = s.start {
				v.visit_lexpr(code, e);
			}
			if let Some(e) = s.end {
				v.visit_lexpr(code, e);
			}
			if let Some(e) = s.step {
				v.visit_lexpr(code, e);
			}
		}
	}
}

fn visit_l_obj_body<V: LVisitor>(v: &mut V, b: &LObjBody) {
	match b {
		LObjBody::MemberList(m) => v.visit_closure(&m.frame_shape),
		LObjBody::StaticMembers(m) => v.visit_closure(&m.frame_shape),
		LObjBody::ObjComp(c) => v.visit_closure(&c.frame_shape),
	}
}

macro_rules! project_variant {
	($lir:expr, $pat:pat => $out:expr) => {
		$lir.project(|__v| match __v {
			$pat => $out,
			_ => unreachable!(),
		})
	};
}
pub(crate) use project_variant;

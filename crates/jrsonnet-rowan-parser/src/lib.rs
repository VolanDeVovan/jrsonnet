#![deny(unused_must_use)]

use event::Sink;
use generated::nodes::{SourceFile, Trivia};
use parser::Parser;
pub use rowan;

mod ast;
mod event;
mod generated;
mod grammar;
mod language;
mod lex;
mod parser;
mod precedence;
mod syntax_error;
mod syntax_kinds;
mod tests;
mod token_set;

pub use ast::{AstChildren, AstNode, AstToken};
pub use generated::nodes;
pub use language::*;
pub use syntax_error::LocatedSyntaxError;
pub use syntax_kinds::SyntaxKind;
pub use token_set::SyntaxKindSet;

pub fn parse(input: &str) -> (SourceFile, Vec<LocatedSyntaxError>) {
	let lexemes = lex::lex(input);
	let kinds = lexemes
		.iter()
		.map(|l| l.kind)
		.filter(|k| !Trivia::can_cast(*k))
		.collect();
	let mut parser = Parser::new(kinds);
	grammar::source_file(&mut parser);
	let events = parser.finish();
	let sink = Sink::new(events, &lexemes);

	let parse = sink.finish();
	(
		SourceFile {
			syntax: parse.syntax(),
		},
		parse.errors,
	)
}

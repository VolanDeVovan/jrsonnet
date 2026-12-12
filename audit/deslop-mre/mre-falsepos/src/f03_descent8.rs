pub fn parse_expr(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_term(depth - 1) } }
pub fn parse_term(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_factor(depth - 1) } }
pub fn parse_factor(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_unary(depth - 1) } }
pub fn parse_unary(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_call(depth - 1) } }
pub fn parse_call(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_index(depth - 1) } }
pub fn parse_index(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_primary(depth - 1) } }
pub fn parse_primary(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_block(depth - 1) } }
pub fn parse_block(depth: u32) -> u32 { if depth == 0 { 0 } else { parse_expr(depth - 1) } }

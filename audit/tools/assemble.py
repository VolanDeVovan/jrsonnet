#!/usr/bin/env python3
"""Assemble DEPENDENCY_GRAPH.json from per-crate graphs (see graph.py).

usage: assemble.py <out/crates.json> <graph-dir> <commit> <dest.json>
"""
import collections
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from graph import tarjan  # noqa: E402

crates_path, gdir, commit, dest = sys.argv[1:5]

SUBSYSTEMS = {
    "jrsonnet-evaluator": {
        "analysis (AST -> LIR)": ["analyze"],
        "lowered IR": ["lir"],
        "values": ["val", "arr", "obj", "owned", "typed"],
        "environment": ["ctx"],
        "execution": ["evaluate", "function", "tla"],
        "state & imports": ["", "import", "async_import"],
        "errors & traces": ["error", "trace", "stack"],
        "output": ["manifest", "integrations", "stdlib"],
        "gc glue": ["gc"],
    },
    "jrsonnet-gc": {
        "object model": ["gcbox", "trace", "member", "proj"],
        "rooting": ["scope", "root", "global", "build"],
        "heap & threads": ["heap", "thread"],
        "collector": ["backend", "barrier"],
        "containers": ["cells", "slots", "slice", "map", "buffer"],
        "strings": ["istr"],
    },
    "jrsonnet-rowan-parser": {
        "syntax kinds": ["generated::syntax_kinds", "syntax_kinds", "token_set", "precedence"],
        "syntax tree": ["language", "ast", "generated::nodes", "generated"],
        "lexing": ["lex"],
        "parsing": ["parser", "marker", "event", "grammar", "syntax_error", ""],
    },
}

# Why an inter-module dependency exists, for the item kinds that carry it.
REASONS = [
    ("field", "data ownership: field/variant of the user type has this type"),
    ("call", "static call"),
    ("type", "type named in a signature, impl header or body"),
    ("const", "constant / static read"),
    ("macro", "macro invocation"),
    ("trait", "trait bound, impl or trait method call"),
]


def reason(to_item):
    last = to_item.rstrip(".")
    if to_item.endswith("()."):
        if "#" in to_item.rsplit("/", 1)[-1] and "impl#" not in to_item:
            return "trait method call (dispatch target decided by impl)"
        return "static call"
    if to_item.endswith("!"):
        return "macro invocation"
    if to_item.endswith("#"):
        return "type named in a field, signature, impl header or body"
    if "#" in to_item.rsplit("/", 1)[-1]:
        return "field / variant / associated item access"
    return "constant, static or free item reference"


def subsystem_of(crate, module):
    m = module.split("::", 1)[1] if "::" in module else ""
    best = None
    for name, mods in SUBSYSTEMS.get(crate, {}).items():
        for prefix in mods:
            if m == prefix or (prefix and m.startswith(prefix + "::")):
                if best is None or len(prefix) > len(best[1]):
                    best = (name, prefix)
    return best[0] if best else "other"


out = {
    "commit": commit,
    "generator": "rust-analyzer scip (default features, host target) + tools/graph.py; tests excluded",
    "crates": json.load(open(crates_path)),
    "packages": {},
}
for crate in SUBSYSTEMS:
    g = json.load(open(f"{gdir}/{crate}.json"))
    for name, gr in g["graphs"].items():
        for e in gr["edges"]:
            kinds = collections.Counter(reason(s["to_item"]) for s in e["sites"])
            e["reasons"] = dict(kinds)
    sub_edges = collections.defaultdict(int)
    for e in g["graphs"]["modules"]["edges"]:
        a, b = subsystem_of(crate, e["from"]), subsystem_of(crate, e["to"])
        if a != b:
            sub_edges[(a, b)] += e["count"]
    nodes = sorted({x for e in sub_edges for x in e})
    adj = collections.defaultdict(list)
    for a, b in sub_edges:
        adj[a].append(b)
    g["graphs"]["subsystems"] = {
        "mapping": SUBSYSTEMS[crate],
        "nodes": nodes,
        "edges": [{"from": a, "to": b, "count": n} for (a, b), n in sorted(sub_edges.items())],
        "scc": [c for c in tarjan(nodes, adj) if len(c) > 1],
    }
    out["packages"][crate] = g
    print(crate, "subsystem scc:", g["graphs"]["subsystems"]["scc"])
json.dump(out, open(dest, "w"), indent=1)

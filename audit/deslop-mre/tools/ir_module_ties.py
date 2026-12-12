#!/usr/bin/env python3
"""Recomputes module-cycle's graph from an IR file, independently of the linter
(src/lint/cycles.rs + src/analysis/code.rs), and prints EVERY tie of every
circle (the linter's text and JSON show 7).
usage: ir_module_ties.py <ir.jsonl> [--tsv out.tsv]"""
import json, sys
from collections import defaultdict

path = sys.argv[1]
tsv = sys.argv[sys.argv.index("--tsv") + 1] if "--tsv" in sys.argv else None
files, defs = [], []
for line in open(path):
    rec = json.loads(line)
    if "file" in rec: files.append(rec["file"])
    if "def" in rec: defs.append(rec["def"])
by_symbol = {d["symbol"]: d for d in defs}
is_module = lambda d: d["kind"] in ("package", "module")
parent = {d["symbol"]: d.get("in") for d in defs if is_module(d)}          # module -> parent module
module_test = {d["symbol"]: d.get("test", False) for d in defs if is_module(d)}
file_test = {f["path"]: f.get("test", False) for f in files}

def ancestors(m):
    while m is not None:
        yield m
        m = parent.get(m)
def tree_test(m): return any(module_test.get(a, False) for a in ancestors(m))
def depth(m): return sum(1 for _ in ancestors(m))
def owner(d): return d.get("in")                                           # the module it is written in
def item_test(d): return d.get("test", False) or file_test.get(d.get("file"), False) or tree_test(d["symbol"] if is_module(d) else owner(d))

def siblings(a, b):
    """(parent, child holding a, child holding b), unless one holds the other or they are in different crates."""
    aa, bb = list(ancestors(a)), list(ancestors(b))
    common = next((x for x in aa if x in bb), None)
    if common is None or common == a or common == b: return None
    ca = next(x for x in aa if parent.get(x) == common)
    cb = next(x for x in bb if parent.get(x) == common)
    return common, ca, cb

def type_syms(t, out):
    if not t: return
    if t.get("symbol"): out.append((t["symbol"], t.get("line")))
    for a in t.get("args", []): type_syms(a, out)
def node_syms(n, out):
    if not n: return
    type_syms(n.get("type"), out)
    if n.get("symbol") and not n.get("qualifier"): out.append((n["symbol"], n.get("line")))
    for c in n.get("children", []): node_syms(c, out)

ties = defaultdict(lambda: defaultdict(lambda: {"items": set(), "sites": set()}))  # parent -> (user, used) -> ..
def add(from_module, file, test, syms):
    if test: return
    for sym, line in syms:
        target = by_symbol.get(sym)
        if target is None or is_module(target) or item_test(target): continue
        sib = siblings(from_module, owner(target))
        if sib is None: continue
        p, user, used = sib
        tie = ties[p][(user, used)]
        tie["items"].add(target["name"]); tie["sites"].add((file, line))

for f in files:
    out = []; node_syms(f.get("body"), out)
    add(f["module"], f["path"], f.get("test", False) or tree_test(f["module"]), out)
for d in defs:
    out = []
    type_syms(d.get("type"), out); type_syms(d.get("implements"), out)
    for p in d.get("params", []):
        type_syms(p.get("type"), out); node_syms(p.get("default"), out)
    for b in d.get("bounds", []): type_syms(b, out)
    for a in d.get("annotations", []): node_syms(a, out)
    node_syms(d.get("body"), out)
    frm = d["symbol"] if is_module(d) else owner(d)
    add(frm, d.get("file"), item_test(d), out)

def sccs(nodes, edges):
    index, low, stack, on, res, counter = {}, {}, [], set(), [], [0]
    sys.setrecursionlimit(10000)
    def visit(v):
        index[v] = low[v] = counter[0]; counter[0] += 1; stack.append(v); on.add(v)
        for w in edges.get(v, ()):
            if w not in index: visit(w); low[v] = min(low[v], low[w])
            elif w in on: low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v: break
            if len(comp) > 1: res.append(sorted(comp))
    for v in nodes:
        if v not in index: visit(v)
    return sorted(res)

rows = []
for p in sorted(ties):
    edges = defaultdict(set)
    for (u, v) in ties[p]: edges[u].add(v)
    nodes = sorted({x for e in ties[p] for x in e})
    for comp in sccs(nodes, edges):
        inside = {e: t for e, t in ties[p].items() if e[0] in comp and e[1] in comp}
        short = lambda m: m.rsplit("::", 1)[-1]
        print(f"module-cycle in `{p}`: {len(comp)} modules, {len(inside)} ties: {', '.join(short(m) for m in comp)}")
        for (u, v), t in sorted(inside.items(), key=lambda kv: (len(kv[1]['items']), kv[0])):
            site = min(t["sites"])
            print(f"   {short(u):>14} -> {short(v):<14} {len(t['items']):3} items, {len(t['sites']):3} sites, first {site[0]}:{site[1]}  [{', '.join(sorted(t['items'])[:6])}{', ...' if len(t['items']) > 6 else ''}]")
            rows.append((p, short(u), short(v), len(t["items"]), len(t["sites"]), f"{site[0]}:{site[1]}", ";".join(sorted(t["items"]))))
if tsv:
    with open(tsv, "w") as out:
        out.write("parent\tuser\tused\titems\tsites\tfirst_site\titem_names\n")
        for r in rows: out.write("\t".join(map(str, r)) + "\n")

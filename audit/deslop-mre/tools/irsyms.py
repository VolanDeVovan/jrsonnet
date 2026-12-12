#!/usr/bin/env python3
"""Dump what each def of an IR file names: resolved symbols and unresolved member/path nodes.
usage: irsyms.py <ir.jsonl> [def-symbol-prefix]"""
import json, sys
path = sys.argv[1]; prefix = sys.argv[2] if len(sys.argv) > 2 else ""
def walk_type(t, out):
    if not t: return
    out.append(("type", t.get("line"), t.get("name"), t.get("symbol")))
    for a in t.get("args", []): walk_type(a, out)
def walk(n, out):
    if not n: return
    k = n.get("kind")
    if k in ("name", "field", "new", "init") or n.get("symbol"):
        out.append((k, n.get("line"), n.get("name"), n.get("symbol")))
    walk_type(n.get("type"), out)
    for c in n.get("children", []): walk(c, out)
for line in open(path):
    rec = json.loads(line)
    d = rec.get("def")
    if not d or not d["symbol"].startswith(prefix): continue
    out = []
    walk_type(d.get("type"), out); walk_type(d.get("implements"), out)
    for p in d.get("params", []): walk_type(p.get("type"), out)
    for b in d.get("bounds", []): walk_type(b, out)
    for a in d.get("annotations", []): walk(a, out)
    walk(d.get("body"), out)
    print(f"== {d['kind']} {d['symbol']}  (in={d.get('in')}, of={d.get('of')}, line={d.get('line')}, test={d.get('test', False)})")
    for k, ln, name, sym in out:
        print(f"   {ln}: {k:5} {name!r:40} -> {sym if sym else '-- unresolved --'}")

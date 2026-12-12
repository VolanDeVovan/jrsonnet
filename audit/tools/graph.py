#!/usr/bin/env python3
"""Build dependency graphs of a cargo workspace from a rust-analyzer SCIP index.

usage: graph.py <index.scip> <out-dir> [crate ...]

For every requested crate (cargo package name) writes <out-dir>/<crate>.json with
nodes, edges (each with every source site) and strongly connected components of:
  modules        where code is written -> module of the referenced definition
  things         type-with-its-impls / free fn / const / macro  (all references)
  types_struct   type -> type, only references from field / variant definitions
  types_full     type -> type, references from definitions and all impl code
  calls          fn/method -> fn/method (static resolution)
  calls_dyn      calls + trait method -> every in-crate impl of it
Only intra-crate edges are kept; test code (modules named tests/test, tests/ dirs,
benches) is excluded.
"""
import collections
import json
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import scip  # noqa: E402

KIND = {3: "assoc_type", 8: "const", 11: "enum", 12: "variant", 15: "field", 17: "fn",
        25: "macro", 26: "method", 29: "module", 49: "struct", 53: "trait", 55: "alias",
        70: "trait_method", 80: "method", 82: "static", 54: "union"}
TYPE_KINDS = {"enum", "struct", "trait", "alias", "union"}
FN_KINDS = {"fn", "method", "trait_method"}

TOK = re.compile(r"(`[^`]*`|[^/#.:!\[\]()`]+)?(\(\S*?\)\.|[/#.:!]|\[(?:`[^`]*`|[^\]]*)\])")


def descriptors(d):
    """'lib/a/impl#[X][T]f().' -> [('lib','/'),('a','/'),('impl','#'),('X','['),('T','['),('f','()')]"""
    out = []
    i = 0
    while i < len(d):
        if d[i] == "[":
            j = i + 1
            if d[j] == "`":
                j = d.index("`", j + 1) + 1
            j = d.index("]", j)
            out.append((d[i + 1:j].strip("`"), "["))
            i = j + 1
            continue
        if d[i] == "`":
            j = d.index("`", i + 1)
            name = d[i + 1:j]
            i = j + 1
        else:
            m = re.match(r"[^/#.:!\[\]()`]*", d[i:])
            name = m.group(0)
            i += len(name)
        if d[i] == "(":
            j = d.index(")", i)
            out.append((name, "()"))
            i = j + 2
        else:
            out.append((name, d[i]))
            i += 1
    return out


def split_symbol(sym):
    parts = sym.split(" ", 4)
    if len(parts) < 5 or parts[0] != "rust-analyzer":
        return None
    return parts[2], parts[4]


def module_of(desc):
    mod = []
    for name, suf in desc:
        if suf != "/":
            break
        mod.append(name)
    return "::".join(mod)


def is_test_path(path, mod):
    if "/tests/" in path or "/benches/" in path or path.endswith("/tests.rs"):
        return True
    return any(p in ("tests", "test") for p in mod.split("::"))


def base_name(x):
    x = x.strip()
    x = re.sub(r"^(&(?:'\w+\s+)?(?:mut\s+)?|dyn\s+|\*(?:const|mut)\s+)+", "", x)
    x = x.split("<", 1)[0].strip()
    return x.rsplit("::", 1)[-1]


def tarjan(nodes, adj):
    sys.setrecursionlimit(100000)
    index = {}
    low = {}
    stack = []
    on = set()
    out = []
    counter = [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in adj.get(v, ()):
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            out.append(sorted(comp))

    for v in nodes:
        if v not in index:
            visit(v)
    return out


def build(index_path, crate):
    docs = [d for d in scip.documents(index_path)]
    # ---- definitions of this crate
    defs = {}  # descr -> info
    by_doc = collections.defaultdict(list)
    for d in docs:
        kinds = {}
        for s in d["symbols"]:
            sp = split_symbol(s["symbol"])
            if sp and sp[0] == crate:
                kinds[sp[1]] = KIND.get(s["kind"], str(s["kind"]))
        for o in d["occurrences"]:
            if not o["roles"] & 1:
                continue
            sp = split_symbol(o["symbol"])
            if not sp or sp[0] != crate:
                continue
            descr = sp[1]
            desc = descriptors(descr)
            kind = kinds.get(descr, "?")
            if desc and desc[-1][1] == "[" and kind == "alias":
                kind = "impl"
            if desc and len(desc) >= 2 and desc[-2] == ("impl", "#") and kind == "alias":
                kind = "impl"
            info = {"descr": descr, "desc": desc, "kind": kind, "file": d["path"],
                    "line": o["range"][0] + 1, "span": o["enclosing"] or o["range"],
                    "module": module_of(desc)}
            if descr in defs:
                continue  # duplicate symbol (cfg alternatives); first wins
            defs[descr] = info
            by_doc[d["path"]].append(info)
    # ---- name -> type definitions, for impl self-type resolution
    type_by_name = collections.defaultdict(list)
    for info in defs.values():
        if info["kind"] in TYPE_KINDS:
            type_by_name[info["desc"][-1][0]].append(info)

    def resolve_named(name, module):
        cands = type_by_name.get(base_name(name), [])
        if not cands:
            return None
        if len(cands) == 1:
            return cands[0]["descr"]
        same = [c for c in cands if c["module"] == module]
        if len(same) == 1:
            return same[0]["descr"]
        # nearest ancestor
        best = max(cands, key=lambda c: len(_common(c["module"], module)))
        return best["descr"]

    def _common(a, b):
        out = []
        for x, y in zip(a.split("::"), b.split("::")):
            if x != y:
                break
            out.append(x)
        return out

    thing_cache = {}

    def thing_of(descr):
        """The 'thing' a definition belongs to: its type (incl. impls), or the free item."""
        if descr in thing_cache:
            return thing_cache[descr]
        desc = descriptors(descr)
        k = 0
        while k < len(desc) and desc[k][1] == "/":
            k += 1
        mod = "::".join(n for n, _ in desc[:k])
        rest = desc[k:]
        if not rest:
            res = None  # a module
        elif rest[0] == ("impl", "#"):
            params = [n for n, s in rest[1:] if s == "["]
            res = None
            if params:
                res = resolve_named(params[0], mod)
            if res is None and len(params) > 1:
                res = resolve_named(params[1], mod)
            if res is None:
                n = 1 + len(params[:2])
                res = _join(desc[:k + n])
        else:
            res = _join(desc[:k + 1])
        thing_cache[descr] = res
        return res

    def _join(desc):
        out = ""
        for name, suf in desc:
            if not re.fullmatch(r"[A-Za-z_0-9]+", name):
                name = "`" + name + "`"
            if suf == "[":
                out += "[" + name + "]"
            elif suf == "()":
                out += name + "()."
            else:
                out += name + suf
        return out

    # ---- references
    refs = []
    for d in docs:
        items = by_doc.get(d["path"])
        if not items:
            continue
        spans = sorted(items, key=lambda i: (i["span"][0], i["span"][1], -i["span"][2], -i["span"][3]))
        for o in d["occurrences"]:
            if o["roles"] & 1:
                continue
            sp = split_symbol(o["symbol"])
            if not sp or sp[0] != crate:
                continue
            to = sp[1]
            if to not in defs:
                # impl pseudo-symbol referenced by `Self`
                continue
            pos = (o["range"][0], o["range"][1])
            enc = None
            for it in spans:
                s = it["span"]
                if (s[0], s[1]) <= pos <= (s[2], s[3]):
                    if enc is None or _inside(s, enc["span"]):
                        enc = it
            if enc is None:
                continue
            refs.append({"from": enc["descr"], "to": to, "file": d["path"], "line": pos[0] + 1})
    return defs, refs, thing_of


def _inside(a, b):
    return (b[0], b[1]) <= (a[0], a[1]) and (a[2], a[3]) <= (b[2], b[3])


def analyze(index_path, crate):
    defs, refs, thing_of = build(index_path, crate)
    graphs = {k: collections.defaultdict(list) for k in
              ("modules", "things", "types_struct", "types_full", "calls", "calls_dyn")}
    # trait method -> impl methods
    impls_of = collections.defaultdict(list)
    for descr, info in defs.items():
        desc = info["desc"]
        if info["kind"] in ("method",) and any(n == "impl" and s == "#" for n, s in desc):
            k = [i for i, (n, s) in enumerate(desc) if (n, s) == ("impl", "#")][0]
            params = [n for n, s in desc[k + 1:] if s == "["]
            if len(params) >= 2:
                impls_of[(base_name(params[1]), desc[-1][0])].append(descr)
    trait_methods = {}
    for descr, info in defs.items():
        if info["kind"] == "trait_method":
            trait_methods[descr] = (info["desc"][-2][0], info["desc"][-1][0])

    def fn_of(descr):
        """innermost fn-like definition a symbol is (for call graph)"""
        info = defs[descr]
        return descr if info["kind"] in FN_KINDS else None

    skipped_test = 0
    for r in refs:
        f, t = defs[r["from"]], defs[r["to"]]
        if is_test_path(r["file"], f["module"]) or is_test_path(t["file"], t["module"]):
            skipped_test += 1
            continue
        site = [r["file"], r["line"], r["from"], r["to"]]
        fm = f["module"] if f["kind"] != "module" else r["from"].rstrip("/").replace("/", "::")
        tm = t["module"] if t["kind"] != "module" else None
        if tm is not None and fm != tm:
            graphs["modules"][(fm, tm)].append(site)
        if f["kind"] == "module" or t["kind"] == "module":
            continue
        ft, tt = thing_of(r["from"]), thing_of(r["to"])
        if ft and tt and ft != tt:
            graphs["things"][(ft, tt)].append(site)
            fk = defs.get(ft, {}).get("kind")
            tk = defs.get(tt, {}).get("kind")
            if fk in TYPE_KINDS and tk in TYPE_KINDS:
                graphs["types_full"][(ft, tt)].append(site)
                if f["kind"] in ("field", "variant", "struct", "enum", "alias", "union") and r["to"] == tt:
                    graphs["types_struct"][(ft, tt)].append(site)
        if f["kind"] in FN_KINDS and t["kind"] in FN_KINDS and r["from"] != r["to"]:
            graphs["calls"][(r["from"], r["to"])].append(site)
            graphs["calls_dyn"][(r["from"], r["to"])].append(site)
            if r["to"] in trait_methods:
                for impl in impls_of.get(trait_methods[r["to"]], ()):
                    if is_test_path(defs[impl]["file"], defs[impl]["module"]):
                        continue
                    graphs["calls_dyn"][(r["to"], impl)].append(
                        [defs[impl]["file"], defs[impl]["line"], r["to"], impl])
    out = {"crate": crate, "definitions": len(defs), "references": len(refs),
           "test_references_skipped": skipped_test, "graphs": {}}
    for name, edges in graphs.items():
        nodes = sorted({a for a, _ in edges} | {b for _, b in edges})
        adj = collections.defaultdict(list)
        for a, b in edges:
            adj[a].append(b)
        comps = [c for c in tarjan(nodes, adj) if len(c) > 1]
        comps.sort(key=len, reverse=True)
        out["graphs"][name] = {
            "nodes": nodes,
            "edges": [{"from": a, "to": b, "count": len(s),
                       "sites": [{"file": x[0], "line": x[1], "from_item": x[2], "to_item": x[3]}
                                 for x in sorted(s)]}
                      for (a, b), s in sorted(edges.items())],
            "scc": comps,
        }
    return out


def sibling_view(mod_graph):
    """deslop-style: per parent module, the cycle among its direct children."""
    ties = collections.defaultdict(lambda: collections.defaultdict(int))
    for e in mod_graph["edges"]:
        a, b = e["from"].split("::"), e["to"].split("::")
        k = 0
        while k < len(a) and k < len(b) and a[k] == b[k]:
            k += 1
        if k == len(a) or k == len(b):
            continue
        parent = "::".join(a[:k])
        ties[parent][("::".join(a[:k + 1]), "::".join(b[:k + 1]))] += e["count"]
    res = {}
    for parent, es in ties.items():
        nodes = sorted({x for e in es for x in e})
        adj = collections.defaultdict(list)
        for a, b in es:
            adj[a].append(b)
        comps = [c for c in tarjan(nodes, adj) if len(c) > 1]
        res[parent] = {"edges": {f"{a} -> {b}": n for (a, b), n in sorted(es.items())}, "scc": comps}
    return res


if __name__ == "__main__":
    index, outdir, crates = sys.argv[1], sys.argv[2], sys.argv[3:]
    for crate in crates:
        res = analyze(index, crate)
        res["module_siblings"] = sibling_view(res["graphs"]["modules"])
        with open(f"{outdir}/{crate}.json", "w") as f:
            json.dump(res, f, indent=1)
        print(f"== {crate}: defs={res['definitions']} refs={res['references']} "
              f"(test refs skipped {res['test_references_skipped']})")
        for name, g in res["graphs"].items():
            sizes = [len(c) for c in g["scc"]]
            print(f"  {name:13} nodes={len(g['nodes']):5} edges={len(g['edges']):5} "
                  f"scc>1: {len(sizes)} sizes={sizes[:12]}")
        for parent, v in sorted(res["module_siblings"].items()):
            for c in v["scc"]:
                print(f"  siblings under {parent}: scc of {len(c)}: {[x.split('::')[-1] for x in c]}")

#!/usr/bin/env python3
"""Exact minimum feedback arc set of the top-level module graph of a crate (DP over subsets).

usage: fas.py <graph.json> [weight: edges|refs|items] [--leaf]
Prints the best linear layering (lowest layer first) and the back edges that violate it,
with the referenced items and first sites.
"""
import collections
import json
import sys

g = json.load(open(sys.argv[1]))
weight = sys.argv[2] if len(sys.argv) > 2 else "edges"
leaf = "--leaf" in sys.argv


def top(m):
    if leaf:
        return m
    p = m.split("::")
    return "::".join(p[:2]) if len(p) > 1 else m


edges = collections.defaultdict(lambda: {"refs": 0, "items": collections.Counter(), "sites": []})
for e in g["graphs"]["modules"]["edges"]:
    a, b = top(e["from"]), top(e["to"])
    if a == b or a == "lib" or b == "lib" and not leaf:
        continue
    if not leaf and (a.count("::") == 0 or b.count("::") == 0):
        continue
    d = edges[(a, b)]
    d["refs"] += e["count"]
    for s in e["sites"]:
        d["items"][s["to_item"]] += 1
        d["sites"].append(s)

nodes = sorted({x for e in edges for x in e})
# restrict to nontrivial SCC members
adj = collections.defaultdict(set)
for a, b in edges:
    adj[a].add(b)


def reach(s):
    seen = {s}
    st = [s]
    while st:
        v = st.pop()
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                st.append(w)
    return seen


R = {n: reach(n) for n in nodes}
scc_nodes = [n for n in nodes if any(m != n and n in R[m] and m in R[n] for m in nodes)]
comps = []
left = set(scc_nodes)
while left:
    n = min(left)
    c = sorted(m for m in left if m in R[n] and n in R[m])
    comps.append(c)
    left -= set(c)


def w(e):
    d = edges[e]
    return {"edges": 1, "refs": d["refs"], "items": len(d["items"])}[weight]


for comp in comps:
    n = len(comp)
    idx = {m: i for i, m in enumerate(comp)}
    if n > 22:
        print(f"SCC of {n} modules is too large for exact DP")
        continue
    # cost[v][mask]: weight of edges v -> u for u NOT in mask (u placed later = lower?)
    # Order: we place modules from lowest layer (depended upon) to highest. An edge a->b
    # (a uses b) is fine iff b is placed before a. Placing v after set S: back edges are
    # v -> u with u not in S (u placed later).
    out = [[0] * n for _ in range(n)]
    for (a, b), d in edges.items():
        if a in idx and b in idx:
            out[idx[a]][idx[b]] = w((a, b))
    INF = float("inf")
    full = (1 << n) - 1
    best = [INF] * (1 << n)
    choice = [-1] * (1 << n)
    best[0] = 0
    for mask in range(1 << n):
        if best[mask] == INF:
            continue
        for v in range(n):
            if mask >> v & 1:
                continue
            c = 0
            row = out[v]
            for u in range(n):
                if u != v and not (mask >> u & 1):
                    c += row[u]
            nm = mask | (1 << v)
            if best[mask] + c < best[nm]:
                best[nm] = best[mask] + c
                choice[nm] = v
    order = []
    mask = full
    while mask:
        v = choice[mask]
        order.append(comp[v])
        mask ^= 1 << v
    order.reverse()
    pos = {m: i for i, m in enumerate(order)}
    total_edges = sum(1 for (a, b) in edges if a in idx and b in idx)
    print(f"\nSCC of {n} modules, {total_edges} edges inside; min feedback arc set by '{weight}' = {best[full]}")
    print("layering (low -> high):", " < ".join(m.split("::", 1)[-1] for m in order))
    back = [(a, b) for (a, b) in edges if a in idx and b in idx and pos[b] > pos[a]]
    for a, b in sorted(back, key=lambda e: -edges[e]["refs"]):
        d = edges[(a, b)]
        items = ", ".join(f"{k.split('/')[-1]}×{v}" for k, v in d["items"].most_common(8))
        s = d["sites"][0]
        print(f"  BACK {a.split('::',1)[-1]:>12} -> {b.split('::',1)[-1]:<12} refs={d['refs']:3} items={len(d['items']):2}  "
              f"{s['file'].split('/src/')[-1]}:{s['line']}  [{items}]")

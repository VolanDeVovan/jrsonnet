#!/usr/bin/env python3
"""usage: summarize_runtime.py <out/runtime> <label> [<label>...]  (first = baseline) -> markdown tables"""
import glob
import json
import os
import re
import sys

d, labels = sys.argv[1], sys.argv[2:]
base = labels[0]
names = sorted({os.path.basename(p)[:-5] for p in glob.glob(f"{d}/*.json") if os.path.getsize(p) > 2})
missing = sorted({os.path.basename(p).split(".rss")[0].rsplit(".", 1)[0] for p in glob.glob(f"{d}/*.rss")} - set(names))

def table(title, key, scale, fmt):
    print(f"### {title}\n")
    print("| workload | " + " | ".join(labels) + " |")
    print("|---|" + "---:|" * len(labels))
    ratios = {l: [] for l in labels}
    for n in names:
        res = {r["name"]: r["summary"][key] for r in json.load(open(f"{d}/{n}.json"))["results"]}
        bm = res[base]["mean"]
        row = []
        for l in labels:
            r = res[l]
            ratios[l].append(r["mean"] / bm)
            row.append(fmt.format(r["mean"] * scale, r["stddev"] * scale) + f" ({r['mean']/bm:.4f})")
        print(f"| {n} | " + " | ".join(row) + " |")
    geo = []
    for l in labels:
        p = 1.0
        for x in ratios[l]:
            p *= x
        geo.append(f"{p ** (1 / max(1, len(ratios[l]))):.4f}")
    print("| **geomean ratio** | " + " | ".join(geo) + " |\n")


table("Время выполнения (hyperfine, wall clock, mean ± σ, мс; в скобках отношение к base)", "time_wall_clock", 1e3, "{:.2f} ± {:.2f}")
table("Исполненные инструкции (perf-счётчик hyperfine, млн, mean ± σ)", "instructions", 1e-6, "{:.3f} ± {:.4f}")
table("Пиковая резидентная память (МиБ, mean ± σ)", "memory_peak_resident", 1 / 1048576, "{:.2f} ± {:.2f}")
if missing:
    print(f"Без hyperfine (команда завершается с ошибкой во всех вариантах): {', '.join(missing)}")


def num(path, pat):
    try:
        m = re.search(pat, open(path).read())
        return m.group(1) if m else "?"
    except OSError:
        return "?"


sample = f"{d}/{names[0]}.{base}.gc" if names else None
if sample and os.path.exists(sample):
    print("\n### Статистика GC (`--gc-print-stats`), пример вывода для base:\n\n```")
    print(open(sample).read().strip())
    print("```\n")
    keys = []
    for line in open(sample):
        m = re.match(r"\s*([A-Za-z_ ]+?)\s*[:=]\s*", line)
        if m:
            keys.append(m.group(1))
    print("Отличия статистики GC от base по всем workload (кроме полей времени):\n")
    diffs = 0
    for n in names:
        try:
            b = [x for x in open(f"{d}/{n}.{base}.gc").read().splitlines() if "time" not in x.lower()]
        except OSError:
            continue
        for l in labels[1:]:
            try:
                o = [x for x in open(f"{d}/{n}.{l}.gc").read().splitlines() if "time" not in x.lower()]
            except OSError:
                continue
            if o != b:
                diffs += 1
                print(f"- {n} / {l}: " + "; ".join(f"`{x.strip()}` → `{y.strip()}`" for x, y in zip(b, o) if x != y))
    if not diffs:
        print("- нет: число аллокаций, байты, число сборок, корни и строки совпадают во всех вариантах")

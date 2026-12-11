#!/usr/bin/env python3
"""Usage: combos.py <controls.json> > matrix.md

controls.json: {"limit": 64, "controls": {"Status": ["All", "Active"], "Type": ["A", "B", "C"]}}
Generates every combination when the product fits within the limit; above that, a set
in which every pair of values of any two controls appears at least once.
"""
import itertools, json, sys

cfg = json.load(open(sys.argv[1]))
ctrls = cfg["controls"]
limit = cfg.get("limit", 64)
names = list(ctrls)
total = 1
for v in ctrls.values(): total *= len(v)

if total <= limit:
    cells = [dict(zip(names, c)) for c in itertools.product(*ctrls.values())]
    mode = f"all {total} combinations"
else:
    pending = {(a, va, b, vb) for a, b in itertools.combinations(names, 2) for va in ctrls[a] for vb in ctrls[b]}
    cells = []
    while pending:
        a, va, b, vb = next(iter(sorted(pending)))
        seed = {a: va, b: vb}
        cell = dict(seed)
        for n in names:
            if n in cell: continue
            def gain(v):
                trial = {**cell, n: v}
                return sum(1 for (x, xv, y, yv) in pending if trial.get(x) == xv and trial.get(y) == yv)
            cell[n] = max(ctrls[n], key=gain)
        covered = {(x, xv, y, yv) for (x, xv, y, yv) in pending if cell.get(x) == xv and cell.get(y) == yv}
        pending -= covered
        cells.append(cell)
    mode = f"{len(cells)} combinations that cover all pairs (the full product would be {total})"

print(f"# Combination matrix\n\nMode: {mode}.\nFill `status` with ok, fail, blocked or unreachable and `evidence` with the file.\n")
print("| id | " + " | ".join(names) + " | status | evidence |")
print("|---|" + "---|" * len(names) + "---|---|")
for i, c in enumerate(cells, 1):
    print(f"| M{i:03d} | " + " | ".join(str(c[n]) for n in names) + " |  |  |")

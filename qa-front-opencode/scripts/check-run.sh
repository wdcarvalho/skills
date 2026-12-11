#!/usr/bin/env bash
# Usage: check-run.sh <REPORT_DIR>
# Closing gate: lists what is missing. Only write the final answer when it prints "READY".
set -uo pipefail
python3 - "$1" <<'PY'
import json, os, re, sys, glob
d = sys.argv[1]; ev = os.path.join(d, "evidence"); miss = []
def read(p): return open(p).read() if os.path.exists(p) else None

inv = read(os.path.join(d, "inventory.md"))
ids = re.findall(r"^\|\s*(S\d+)\s*\|", inv or "", re.M)
if not ids: miss.append("inventory.md has no rows `| S01 | name | click path | type |`")
for s in ids:
    if not glob.glob(os.path.join(ev, f"sweep-{s}-*.json")): miss.append(f"{s}: check-screen.sh missing (sweep/layout)")

cands = []
for f in glob.glob(os.path.join(ev, "candidates-*.txt")):
    suf = os.path.basename(f)[len("candidates-"):-4]
    for m in re.finditer(r"^\s+(C\d+) ", open(f).read(), re.M): cands.append(f"{suf} {m.group(1)}")
tri = read(os.path.join(d, "triage.md")) or ""
for c in cands:
    if not re.search(rf"^\|?\s*{re.escape(c)}\s*\|", tri, re.M): miss.append(f"triage.md: candidate {c} has no decision (ISSUE-xxx, observation: reason or discarded: reason)")

pr = read(os.path.join(d, "probes.md")) or ""
for p in ["P-OFFLINE", "P-KEYBOARD", "P-DIALOGS", "P-POPOVERS", "P-FORMS", "P-WIDTHS"]:
    m = re.search(rf"^\|?\s*{p}\s*\|\s*([^|]+)\|", pr, re.M)
    if not m or not m.group(1).strip(): miss.append(f"probes.md: {p} has no result (ok, fail, or n/a: reason)")

for mf in sorted(glob.glob(os.path.join(d, "matrix*.md"))):
    for row in re.findall(r"^\|\s*(M\d+)\s*\|(.*)$", open(mf).read(), re.M):
        cols = [c.strip() for c in row[1].split("|")]
        if len(cols) < 3 or not cols[-3]: miss.append(f"{os.path.basename(mf)}: {row[0]} has no status")

rp = os.path.join(d, "report.json")
if not os.path.exists(rp): miss.append("report.json does not exist")
else:
    try:
        r = json.load(open(rp))
        for i in r.get("issues", []):
            rep = i.get("replays", {})
            if i.get("confidence") == "confirmed" and rep.get("reproduced", 0) < 1: miss.append(f"{i.get('id')}: confirmed without a replay")
            for sc in i.get("evidence", {}).get("screenshots", []):
                if not os.path.exists(os.path.join(d, sc)): miss.append(f"{i.get('id')}: screenshot {sc} does not exist")
            if not i.get("expected_source"): miss.append(f"{i.get('id')}: no expected_source")
    except Exception as e: miss.append(f"report.json is invalid: {e}")
ch = read(os.path.join(d, "charters.md")) or ""
fids = re.findall(r"^\|\s*(F\d+)\s*\|", ch, re.M)
if not fids: miss.append("charters.md has no rows `| F001 | ... |`")
if os.path.exists(rp):
    try:
        cov = {c.get("id") for c in json.load(open(rp)).get("coverage", [])}
        for f in fids:
            if f not in cov: miss.append(f"{f}: is in charters.md and missing from report.json coverage")
    except Exception: pass
if not os.path.exists(os.path.join(d, "map.json")): miss.append("map.json does not exist")

if miss:
    print(f"MISSING {len(miss)}:"); [print(" -", m) for m in miss]; sys.exit(1)
print("READY")
PY

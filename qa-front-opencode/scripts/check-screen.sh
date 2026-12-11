#!/usr/bin/env bash
# Usage: REPORT_DIR=... check-screen.sh <tab> <screen-id> [scope-selector]
set -euo pipefail
TAB="$1"; ID="$2"; SCOPE="${3:-}"
: "${REPORT_DIR:?set REPORT_DIR}"
B="${BROWSE:-$HOME/.local/share/opencode-browse/node_modules/.bin/browse}"
REF="$(cd "$(dirname "$0")/../references" && pwd)"
EV="$REPORT_DIR/evidence"; mkdir -p "$EV"
VW=$("$B" eval --tab "$TAB" "innerWidth")
SUF="$ID-w$VW"
"$B" eval --tab "$TAB" "$(cat "$REF/sweep.js")" > "$EV/sweep-$SUF.json"
if [ -n "$SCOPE" ]; then
  "$B" eval --tab "$TAB" "(() => { const SCOPE = $(printf '%s' "$SCOPE" | python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))'); return $(cat "$REF/layout.js"); })()" > "$EV/layout-$SUF.json"
else
  "$B" eval --tab "$TAB" "$(cat "$REF/layout.js")" > "$EV/layout-$SUF.json"
fi
"$B" screenshot --json "{\"tab\":$TAB,\"path\":\"$EV/screen-$SUF.png\",\"fullPage\":true}" > /dev/null
if [ -s "$REPORT_DIR/pii-mask.txt" ]; then
  python3 - "$REPORT_DIR/pii-mask.txt" "$EV/sweep-$SUF.json" "$EV/layout-$SUF.json" <<'PY'
import sys
terms = [t.strip() for t in open(sys.argv[1]) if t.strip()]
for f in sys.argv[2:]:
    s = open(f).read()
    for t in sorted(terms, key=len, reverse=True): s = s.replace(t, "[REDACTED]")
    open(f, "w").write(s)
PY
fi
python3 - "$EV/sweep-$SUF.json" "$EV/layout-$SUF.json" "$SUF" "$VW" <<'PY' | tee "$EV/candidates-$SUF.txt"
import json, sys
s = json.load(open(sys.argv[1])); l = json.load(open(sys.argv[2])); sid, vw = sys.argv[3], sys.argv[4]
out = []
for c in s.get("contrast", []): out.append(f"contrast | {c['ratio']}:1 < {c['min']}:1 | {c['fontSize']}px | \"{c['text']}\" | {c['count']} occurrences")
for c in s.get("clipped", []):
    if c["kind"] != "ellipsis" or not c.get("title"): out.append(f"clipped-text ({c['kind']}) | \"{c['text']}\"")
for c in s.get("unnamedControls", []): out.append(f"unnamed-control | {c}")
for c in s.get("imagesWithoutAlt", []): out.append(f"image-without-alt | {c}")
for c in s.get("ariaState", []): out.append(f"aria ({c['kind']}) | {c.get('control') or c.get('highlighted')}")
if s.get("horizontalScroll"): out.append("horizontal-scroll | scrollWidth > innerWidth")
for m in s.get("liveMessages", []): out.append(f"on-screen-message | \"{m}\"")
for o in l.get("overlaps", []): out.append(f"overlap | {o['a']} x {o['b']} | {o['overlapPx']}px")
for o in l.get("overflow", []): out.append(f"overflow ({o['kind']}) | {o['el']} | {o.get('outPx','')}px")
for o in l.get("misaligned", []): out.append(f"misaligned ({o['axis']}) | {o['container']} | {[x if isinstance(x,str) else x['el'] for x in o['off']]}")
for o in l.get("inconsistentGap", []): out.append(f"spacing ({o['axis']}) | {o['container']} | usual {o['usual']}px | {[(x['between'], x['gap']) for x in o['odd']]}")
print(f"SCREEN {sid} width {vw}px: {len(out)} candidates")
for i, line in enumerate(out, 1): print(f"  C{i:02d} {line}")
pt = l.get("popoverTriggers", [])
if pt: print(f"POPOVERS/TOOLTIPS to open ({len(pt)}): " + "; ".join(f"{p['el']} [{p['how']}]" for p in pt))
PY

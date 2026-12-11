#!/usr/bin/env bash
# Usage: init-run.sh <output-directory>   -> prints the created REPORT_DIR
set -euo pipefail
OUT="${1:-.qa-reports}"
D="$OUT/run-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$D/evidence"
cat > "$D/inventory.md" <<'T'
# Inventory

One row per screen, view, dialog, popover, tooltip, menu and expanded card within the scope.
Type: screen, dialog, popover, tooltip, menu, card.
Scope selector: empty for a whole screen; for the others, the CSS selector that contains only that element (e.g. `[role=dialog]`).

| id | name | click path from the start URL | type | scope selector |
|---|---|---|---|---|
T
cat > "$D/charters.md" <<'T'
# Charters

One row per control in scope: each filter, button, tab, field, sort, menu item and card action.

| id | screen | control | values or actions to test | final state that proves ok | side effect (network, message) | source of the expected | heuristics |
|---|---|---|---|---|---|---|---|
T
cat > "$D/probes.md" <<'T'
# Mandatory probes

Result: ok, fail (with ISSUE-xxx), or n/a: concrete reason.

| probe | result | evidence |
|---|---|---|
| P-OFFLINE |  |  |
| P-KEYBOARD |  |  |
| P-DIALOGS |  |  |
| P-POPOVERS |  |  |
| P-FORMS |  |  |
| P-WIDTHS |  |  |
T
cat > "$D/triage.md" <<'T'
# Candidate triage

One row per candidate printed by check-screen.sh (e.g. `S03-w1280 C02`).
Decision: ISSUE-xxx, observation: reason, or discarded: reason.

| candidate | decision |
|---|---|
T
cat > "$D/mutations.md" <<'T'
# Mutation log

| when | record | action | new state |
|---|---|---|---|
T
: > "$D/pii-mask.txt"
echo "$D"

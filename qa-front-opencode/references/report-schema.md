# Report schema for agents (`report.json`)

The main report is JSON, for another agent to consume without the original conversation.
Evidence paths are relative to the run folder.
No field carries a CPF, bank data, an address or a phone number: use the format or `[REDACTED]`.

## Structure

```json
{
  "schema": "qa-front-opencode/1",
  "run": {
    "id": "run-20261210T180500Z",
    "started_at": "2026-12-10T18:05:00Z",
    "mode": "deep",
    "target": { "url": "http://localhost:3000/example", "screen": "screen name", "env": "local" },
    "app_commit": "abc1234 or null",
    "expected_source": ["Linear ABC-123", "Figma <link>"],
    "viewport": "1400x820"
  },
  "verdict": "failed",
  "summary": {
    "by_severity": { "critical": 0, "high": 1, "medium": 2, "low": 1 },
    "by_status": { "ok": 12, "fail": 4, "blocked": 1, "unreachable": 0 },
    "features_total": 17
  },
  "coverage": [
    {
      "id": "F001",
      "action": "Filter the list by status",
      "expected": "The list shows only rows with the chosen status",
      "expected_source": "Linear ABC-123",
      "side_effects": ["GET /api/items?status=... returns 200"],
      "status": "ok",
      "evidence": []
    }
  ],
  "issues": [
    {
      "id": "ISSUE-001",
      "feature": "F004",
      "title": "Save button does not respond after editing the second field",
      "severity": "high",
      "category": "functional",
      "confidence": "confirmed",
      "replays": { "executed": 3, "reproduced": 3 },
      "url": "http://localhost:3000/example",
      "expected": "Clicking Save writes the data and shows the success message",
      "expected_source": "Linear ABC-123",
      "observed": "Nothing happens and no request is sent",
      "repro_steps": [
        { "n": 1, "action": "navigate", "target": "http://localhost:3000/example" },
        { "n": 2, "action": "fill", "target": "role=textbox[name=\"Name\"]", "args": { "value": "synthetic text" } },
        { "n": 3, "action": "click", "target": "role=button[name=\"Save\"]" }
      ],
      "preconditions": "Logged-in test session, synthetic data loaded",
      "evidence": {
        "screenshots": ["evidence/issue-001-before.png", "evidence/issue-001-result.png"],
        "console": [{ "type": "error", "text": "TypeError: x is undefined", "source": "app.js:120" }],
        "network": [{ "method": "POST", "url": "/api/items", "status": null, "note": "request not sent" }],
        "contains_pii": false
      },
      "suspected_area": { "hypothesis": true, "note": "Submit handler of the edit form" },
      "acceptance_check": "Repeat repro_steps. Expected: POST /api/items returns 2xx and the success message shows up. No new console error."
    }
  ],
  "regression": null,
  "observations": [
    { "area": "keyboard", "note": "Tab goes through the fields in visual order", "criterion": "design system standard", "evidence": [] }
  ],
  "limits": ["Export flow not tested: it depends on an external integration unavailable in HML"],
  "blocked": [
    { "feature": "F009", "reason": "HML API down during the run", "attempted": "3 attempts to load the screen" }
  ]
}
```

## Fields

- `verdict`: `passed`, `failed` or `inconclusive`.
- `coverage[].status` and `issues[]`: `ok`, `fail`, `blocked` or `unreachable`. Every `coverage` item with `fail` points to at least one issue.
- `issues[].confidence`: `confirmed` (reproduced by replay), `intermittent` (reproduced in part of the replays, with the rate in `replays`) or `seen-once` (only when the replay was not possible, with the reason in `limits`).
- `issues[].severity` and `category`: values from `issue-taxonomy.md`.
- `issues[].evidence.console[]`: copy `type`, `text` and, when present, `source`, `url` and `line` as `console read` returned them. A missing field stays missing: do not fill it in by inference.
- `issues[].evidence.network[]`: `status` is `null` when the exchange got no response; add `duration_ms`.
- One issue per root cause. Two faces of the same defect (the server rejects a valid value AND the screen shows success) can become two issues only when each one requires a different fix; link them with `related: ["ISSUE-NNN"]`.
- `issues[].repro_steps`: executable steps. `action` is the name of an OpenCode Browse tool (`navigate`, `click`, `fill`, `select`, `press`, `wait_for`, `emulate`, `eval`, `execute`), `target` is a stable selector (`role=...[name="..."]`), never a ref or a coordinate, and the tool's other arguments go in `args` (e.g. `{"action":"emulate","args":{"viewport":{"width":390,"height":844,"deviceScaleFactor":1,"mobile":false}}}`, `{"action":"click","target":"role=button[name=\"Save\"]","args":{"clickCount":2}}`). Each step must turn into a `browse <action> --json` command without translation.
  A finding that came from a script (`check-screen.sh`, `focus-visible.js`, `dialog-focus.js`) ends with a step `{"action":"script","args":{"file":"scripts/check-screen.sh","field":"contrast"}}` (or the `.js` used and the field of the result) after the navigation steps to the screen.
- `issues[].suspected_area`: always marked `hypothesis: true`. This skill does not read the code to diagnose, so this is a guess by whoever observed it.
- `issues[].acceptance_check`: how the fixing agent proves the fix, with what to observe.
- `regression`: `null` or `{ "baseline": "<path>", "fixed": [...], "new": [...], "still_open": [...] }`, comparing only against the same coverage.
- `observations`: what was seen without a defined expected behavior. It does not go into `issues` and does not change the verdict.
- `run.viewport`: emulated size and measured usable area (`"emulated 1400x820, usable 1273x745"`).
- `limits` and `blocked`: nothing disappears silently.

## Learned map (`map.json`)

Written at the end of every deep run, in the same folder as `report.json`, for fast mode to reuse.
It contains no personal data and no sensitive typed value.

```json
{
  "schema": "qa-front-opencode-map/1",
  "screen": "screen name",
  "url": "http://localhost:3000/example",
  "learned_at": "2026-12-10T18:05:00Z",
  "features": [
    {
      "id": "F001",
      "action": "Filter the list by status",
      "steps": [
        { "action": "select", "target": "role=combobox[name=\"Status\"]", "args": { "values": ["Active"], "by": "label" } },
        { "action": "click", "target": "role=button[name=\"Filter\"]" }
      ],
      "expected": "The list shows only rows with the chosen status",
      "expected_source": "Linear ABC-123",
      "observable": "role=row count and the text of the Status column",
      "side_effects": ["GET /api/items?status=... returns 200"],
      "last_status": "ok"
    }
  ]
}
```

## Suggested reading order for the fixing agent

1. `verdict` and `summary`.
2. `issues`, from most to least severe.
3. For each issue: `repro_steps`, `expected`, `observed`, `evidence`, `acceptance_check`.
4. `limits` and `blocked`, to know what was not proven.

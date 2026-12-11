# qa-front-opencode

**Report-only front-end QA: tests the screen in the real browser and hands over a report for another agent to fix later.**

The agent drives the person's browser through the OpenCode Browse extension, tests the whole screen and writes `report.json`, with reproduction steps, evidence and an acceptance criterion in each issue.
It never fixes anything; fixing belongs to the [`qa-front-fix`](../qa-front-fix/) skill.

## Why it is a runbook

The skill was written to conduct smaller models, which miss things when they have to remember what to check.
That is why it is an 8-step runbook, each step with a checkable "Done when", and the measuring is left to scripts:

| Script | What it does |
|---|---|
| `scripts/init-run.sh` | Creates the run folder with the tables to fill in (inventory, charters, mandatory probes, triage, mutations). |
| `scripts/check-screen.sh` | One command per screen, dialog or popover: measures contrast, clipped text, ARIA state, overlap, overflow, alignment and spacing, takes a screenshot and prints the numbered candidates. |
| `scripts/combos.py` | Generates the combination matrix for a group of controls: all of them up to 64, above that a set that covers every pair. |
| `scripts/check-run.sh` | Final gate: lists what is missing and only prints `READY` when every inventory item was swept, every candidate was decided, and every mandatory probe has a result. |

## Requirements

- The [`browse-opencode`](../browse-opencode/) skill connected to the browser.
- A local or staging (HML) environment; the skill asks before running against any other target.

## Installation

```bash
cp -r qa-front-opencode browse-opencode ~/.claude/skills/
```

The script paths in `SKILL.md` assume `~/.claude/skills/qa-front-opencode`.

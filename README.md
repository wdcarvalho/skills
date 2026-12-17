# Skills

Skills for coding agents, written in English and meant to run in Claude Code and OpenCode.

Each folder at the root is a skill: a `SKILL.md` with the behavior and the supporting files it references.

## Contents

| Skill | What it is for |
|---|---|
| [`orchestrate-agents`](orchestrate-agents/) | Splits a large job into waves: facts, foundation, parallel packages, independent verification, correction, and a close with a PR. The main session plans and decides; cheaper agents execute. |
| [`browse-opencode`](browse-opencode/) | Drives the person's real browser from WSL through the OpenCode Browse extension: relay, pairing, connection, and common errors. |
| [`qa-front-opencode`](qa-front-opencode/) | Report-only front-end QA: a step-by-step runbook with measurement scripts tests the screen in the real browser and hands a report to another agent to fix. |
| [`qa-front-fix`](qa-front-fix/) | Fixes the bugs from `qa-front-opencode`'s report, one per root cause, and closes with a regression run. |
| [`wsl-browser-cdp`](wsl-browser-cdp/) | Drives a Windows Chromium-based browser (Edge or Chrome, auto-detected) from WSL over CDP with Playwright for automated browser tests and multi-viewport regression runs; isolated profile, full Playwright API, faster than the extension path. |

## Installation

Copy the skill folder into the agent's skills directory.

For all projects:

```bash
cp -r orchestrate-agents ~/.claude/skills/
```

For a single project:

```bash
mkdir -p .claude/skills
cp -r orchestrate-agents .claude/skills/
```

The `SKILL.md` carries the frontmatter (`name` and `description`) the agent uses to decide when to load the skill.

The `orchestrate-agents` skill also ships a Claude Code hook, `hooks/pre_delegate.py`, that refuses a delegation whose task does not point to a valid `.prompt.md`; install it as a `PreToolUse` hook on `mcp__t3-code__delegate_task` with `python3 ~/.claude/skills/orchestrate-agents/hooks/pre_delegate.py`.
Its `scripts/report.py leverage` shows the first-pass rate of each pair of role and model, so the head measures the leverage instead of guessing it.

## How a skill is written

- `SKILL.md`: behavior, rules, and criteria. It is the file the agent loads.
- `README.md`: what the skill does, why it exists, and how to use it.
- `templates/`: ready-made texts the skill tells the agent to copy and fill in, instead of rewriting them on every use.

## License

No license set so far. If you want to reuse it, open an issue to talk.

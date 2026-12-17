# Orchestrate Agents (orchestrate-agents)

## What it does

The skill teaches the main session, the head, to plan, specify, and verify the work.
The head keeps the most intelligent model of the round, because it carries the only memory of the decision.
Executors on cheaper models, from the same provider or another one, carry out the implementation, the tests, the reviews, and the corrections.
The head does not run code, does not run the suite, and does not commit, push, or open a PR.

## Choosing the head and the executors

The head is the most intelligent model available to the user, whatever the provider, and it is never downgraded to save money.
The executor is the cheapest model that does the task well, and the head picks it per task, not per role:

| Task | Tier | Example |
|---|---|---|
| Mechanical: PR text, commit fixup, rename, one log line | cheapest reliable, low effort | Haiku-class, DeepSeek Flash-class |
| Well-specified implementation, single file, decision written in the brief | cheap, high effort | Haiku-class or Sonnet-class |
| Multi-file implementation, cross-package contract, migration | mid, high effort | Sonnet-class |
| Ambiguous diagnosis, security review, final close with the PR | strongest below the head | Sonnet-class, or the best below Opus |

The executor may come from the head's provider or from another one:
- an Opus 5.5 head launches Sonnet for a multi-file implementation and Haiku for mechanical work;
- an Opus 5.5 head launches DeepSeek V4.1 Flash on opencode for a well-specified implementation.

Provider and model are always passed together and taken from the provider's own list, confirmed with one trivial launch before the wave.
A pair that fails stops the wave and is reported; the head never falls back to its own model.
When the request names the models, the head uses them and does not switch on its own.

## Choosing the mode

Running several agents at once pays only when the work splits into independent units, each with an automatic pass or fail check, and the results merge trivially or by score.
The head reads the shape of the request and picks one of six modes, combining them when it fits:

| Mode | Fits |
|---|---|
| A. Best of N | one task with high design variance and a script that scores it, such as tests plus a measured p90 |
| B. Fan-out | many independent items of the same shape, such as N Wiz or Sonar findings or tests for N modules |
| C. Reviews by focus | a finished change, one reviewer per theme |
| D. Hypotheses | a hard bug or slowdown, one read-only fact-finder per plausible cause |
| E. QA matrix | behavior that depends on combinations, one tester per row or block of cells |
| F. Coupled feature | one feature whose parts depend on each other, run in the waves of section 4 |

When two modes fit equally, or the request has no unit count and no judge, the head asks the user one question before launching anything.
The full rules are in section 0 of `SKILL.md`.

## Why

The head model costs more and burns context fast when it receives code and command output.
A large job gets lost when an agent gets stuck in the middle, so it is split into small commits with a push.
A well-instructed cheap executor delivers well when the decision already comes written in the brief.
The head writes each brief as if it were about to do the work itself, with its own steps, traps, and checks, so the executor runs the head's judgment and not only a specification.
Independent verification found a defect in every real round, including in already merged code.

## What is inside

| File | What it is for |
|---|---|
| `SKILL.md` | Behavior rules for the main session, roles, waves, and rules for each turn. |
| `templates/context.md` | Single round context, with the decision, the models of the round, contracts, facts, and fixed rules. |
| `templates/agent-task.md` | Short prompt sent to each agent, pointing to the context and the brief. |
| `templates/brief-implementation.md` | Implementation brief, used for the foundation and the parallel packages. |
| `templates/brief-tester.md` | Independent test brief, done from the outside against the written decision. |
| `templates/brief-reviewer.md` | Review brief by theme, with mandatory proof for each finding. |
| `templates/brief-correction.md` | Correction brief, with the rule decided for each finding. |
| `templates/brief-closing-and-pr.md` | Brief for the closing agent, which checks the code, documents it, and opens the PR. |
| `templates/harness-feedback.md` | Format of the `HARNESS_FEEDBACK` block, in which the agent reports harness friction. |
| `scripts/brief.py` | Lints a brief, builds the `.prompt.md` the agent receives, and checks a built prompt. Python 3, standard library only. |
| `hooks/pre_delegate.py` | Claude Code hook that refuses a delegation whose task does not point to a valid built prompt. |
| `scripts/report.py` | Records runs and friction blocks in a local SQLite database, aggregates frictions by fingerprint, and measures leverage per role and model. Python 3, standard library only. |
| `scripts/test_report.py` | Tests for `report.py` with `unittest`. |

## How to use

1. The user asks for the orchestration and says which models to use, or leaves the choice to the head.
   The head picks the mode from section 0 of `SKILL.md`, or asks when two modes fit equally.
2. Copy `templates/context.md` to the working folder outside the repository and fill it in, including the models of the round.
3. For each agent, write a brief from the right template and send `templates/agent-task.md` as the short prompt, pointing to the brief and the context.
   Launch each agent in its own worktree, with provider and model explicit and recording its ID, as in sections 1 and 11 of `SKILL.md`.
4. Launch the waves in the order of the "Waves" section of `SKILL.md`.
5. Run the independent verification before calling the delivery done.
6. Launch the corrections, split by theme.
7. Do the close with the PR.
8. Deliver the final summary.

## HARNESS_FEEDBACK (autoimprovement)

The skill improves with the friction agents run into while using it.
When finishing, each agent writes up to 3 plain-text blocks in the "Harness friction" section of the report:

```
HARNESS_FEEDBACK
target: skill|template|tool|sandbox|config|output-contract|other
ref: <file or name, optional>
obstacle: <required, no personal data, secret, or log excerpt>
workaround: <optional, empty if blocked>
severity: blocked|costly-workaround|cheap-workaround
END_HARNESS_FEEDBACK
```

Harness friction is an ambiguous brief, a missing or broken template, a tool, sandbox, configuration, or output contract.
A product defect goes in "Findings" and a business question in "Pending", never in a block.
The agent never writes the fingerprint: the parser computes the hash of the normalized `target`, `ref`, and `obstacle`, so "30s timeout", "300s", and "45 s" fall into the same group.
The parser masks email, CPF, CNPJ, phone, bank details, and tokens before truncating, discards the invalid block whole, and never raises.
The block is context, not proof, and does not change the task result.

### Database and commands

The main session records each return in `~/.orchestrate-agents/runs.sqlite`, in a 700 directory and with a 600 file.

```
python3 scripts/report.py init
python3 scripts/report.py add-run < run.json
python3 scripts/report.py add-feedback --run <id> --file <report>
python3 scripts/report.py frictions --since 30d --top 20 [--json]
python3 scripts/report.py mark-fixed <fingerprint> --ref <PR or commit>
python3 scripts/report.py list-runs
python3 scripts/report.py leverage --since 30d
```

`leverage` prints, per pair of role and model, the runs, the first-pass rate, the average attempts per item, and the escalations, and it is how the head checks the table of section 1.

### Installing the launch hook

In Claude Code, install `hooks/pre_delegate.py` as a `PreToolUse` hook on `mcp__t3-code__delegate_task` with `python3 ~/.claude/skills/orchestrate-agents/hooks/pre_delegate.py`, and the delegation that does not point to a valid `.prompt.md` is refused before it starts.

`frictions` groups by fingerprint and orders by the ones that repeat the most, with the highest severity seen, the total, the number of runs, and the last run.
`mark-fixed` marks what is already in the database as fixed, and the same friction that comes back enters as open and makes the group reappear as `open`.
Use `--db <path>` to point to another database.
The previous version used `~/.orquestrar-agentes/runs.sqlite`; that file is not migrated automatically.

### Always on, with a flag to turn it off

Harness feedback is not a two-week phase: it stays on by default in every round.
Reviewing the frictions is recommended and does not block collection.
To turn it off, set `ORCHESTRATE_HARNESS_FEEDBACK=0` (the default is `1`) or pass `--no-harness-feedback` to `add-feedback`.
The old `ORQUESTRAR_HARNESS_FEEDBACK` variable is still read when the new one is unset.
When off, delete the "Harness feedback" section and the `friction` line from `templates/context.md`: no brief requires the block and the parser ignores whatever comes, without an error.

### Tests

```
cd orchestrate-agents
python3 -m unittest scripts/test_report.py
```

## Example of a turn

During the work: "Wave 2 done, foundation committed, and two packages launched in parallel with no file contention."
At the end: "Delivered in three items, with one real-environment pending item that depends on you."

## Limits

The skill does not replace human review.
It depends on the head model being the most intelligent of the round and on executors capable of following a well-written brief.
It does not validate in a real environment by itself, and that step stays with whoever delivers.
`report.py` only records and aggregates: it does not decide or fix anything, and the friction it shows still needs human reading.

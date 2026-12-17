---
name: orchestrate-agents
description: Use when the user asks to orchestrate, coordinate, or delegate a large job to cheaper subagents, to run several agents in parallel (best of N, many similar tasks, reviews by focus, competing hypotheses, a QA matrix), or says the main agent should only plan and not execute.
---

# Orchestrate Agents

## Purpose

This skill extracts the most out of a cheap model with the intelligence of a more expensive one.
The head, the most intelligent model of the round, spends it on the brief, the criteria, and the verification, so the cheap executor gets it right on the first attempt.
Improve the brief before raising the tier: a bigger model is the last resort, not the first fix.
Measure the result with `scripts/report.py leverage`, which shows the first-pass rate of each pair of role and model.

## Main session behavior

Diagnose, decide, specify, read reports, and relaunch.
Do not edit code, run the suite, commit, push, or open a PR.
Write one line per turn while the work runs.
Deliver a single short summary at the end and stop, with no table and no progress report beyond the one line per turn.
Point to the template path in `templates/` instead of copying its text.

## 0. Choosing the mode

Before planning, pick one mode for the round, because the mode decides what runs in parallel, who judges, and how the results come together.

| Mode | Use when | What runs in parallel | Who judges | How results come together |
|---|---|---|---|---|
| A. Best of N | one task whose design varies a lot between runs and whose result a script can score, such as tests plus a measured p90 | 3 to 5 executors on the same brief, each in its own worktree | the head runs the same scoring script on every candidate | keep the best score, discard the rest |
| B. Fan-out | many independent items of the same shape: N lint, Wiz, or Sonar findings, tests for N modules, one dependency bump in N repositories | one executor per item or per batch, with disjoint files | each item's own check | one commit per item, one PR per batch |
| C. Reviews by focus | a finished change that needs independent checks | one reviewer per theme: security and personal data, performance with real volume, quality and consistency, accessibility | proof per finding, as in section 5 | the head decides the corrections, as in section 6 |
| D. Hypotheses | a hard bug or a slowdown with 2 to 5 plausible causes | one read-only fact-finder per hypothesis | evidence that confirms or rules out, with file and line | the head keeps the confirmed cause and writes one fix brief |
| E. QA matrix | behavior that depends on combinations of filter, profile, screen size, or browser | one tester per row or block of cells | pass or fail per cell, with a print or a note | the head merges the matrix and sends the failures to correction |
| F. Coupled feature | one feature whose schema, contract, and screen depend on each other | only the disjoint packages after the foundation, as in section 4 | the quality gate of section 5b | as in section 4 |

### When parallel pays

Run units in parallel only when all three hold: the units do not depend on each other, each one has an automatic pass or fail check, and merging is trivial or a choice by score.
When one of the three fails, use mode F or a single executor.
Do not split the core of a coupled feature across agents: in a measured round, one orchestrated feature took 2.4 times the active time of a single executor and cost 21 times more.
Cost grows with the number of agents, and the time never drops below the slowest unit plus the merge.
Cap the agents at what the machine sustains when each one brings up its own back end, front end, and database.
Use mode A only with a scoring script the head can run: without one, N candidates become N human reviews.

### Picking the mode from the request

Read the shape of the work, not the words: count the units, check whether they share files, and look for a number that can judge.
- Many items of the same kind, named or countable: B.
- A defect or a slowdown whose cause is unknown: D.
- A review, an audit, or a finished PR to check: C.
- Testing every filter, every profile, or a list of combinations: E.
- A new feature, screen, or endpoint: F.
- Add A to the riskiest piece of F when it carries a measurable risk, such as query latency or an algorithm, and a script can score it.

Modes combine: a feature usually runs F, then C and E on the result.
When two modes fit equally, or the request gives no unit count and no judge, ask the user one question before launching anything: the candidate modes, what each would run, and your recommendation first.
State the chosen mode in one line at the start, and write it in the "Mode of the round" section of the context.

## 1. Roles and models

The main session is the head: the most intelligent model of the round, and the only one that decides.
The head diagnoses, decides, writes the briefs, reads the cards, and relaunches.
The executor implements, tests, reviews, fixes, and closes, on the cheapest model that does the task well.

### Choosing the head

The head carries the round's only memory: the decision, the contracts, and the state of every agent.
Keep it on the most intelligent model the user has, whatever the provider, for example Opus 5.5 on Claude or the strongest DeepSeek model on opencode.
Never downgrade the head to save money: a weaker head loses the decision and the round restarts.
Use the head model that the request names; with none named, keep the model the session already runs.
Never launch an executor with the head's model by omission: the head's model is not the executor's default.

### Choosing the executor by task

| Task | Tier | Example |
|---|---|---|
| Mechanical: PR text, a commit fixup, a rename, one log line | cheapest reliable, low effort | a Haiku-class model, a DeepSeek Flash-class model |
| Well-specified implementation, single file, decision written in the brief | cheap, high effort | a Haiku-class or Sonnet-class model |
| Multi-file implementation, cross-package contract, a migration | mid, high effort | a Sonnet-class model |
| Ambiguous diagnosis, security review, the final close with the PR | the strongest executor below the head | a Sonnet-class model, or the best the provider offers below the head |
| A tool only one model reaches, such as a connector | the model that has the tool | as the request names it |

Read the difficulty from the brief, not from the role name: the same role can need two tiers in two rounds.
Use the executor models the request names and do not switch on your own.
With no executor named, the head chooses by this table, states the choice in the summary, and records it in the run record.
Never hand the executor a problem without the decision already made.
Do not climb a tier to feel safe: prefer one more verification round over one more expensive model.
When a card shows the task outgrew its tier, relaunch that item one tier up, not the whole wave.

### Mixing providers

The executor may come from the head's provider or from another one; the vendor does not decide the round, the head does.
- Same provider: an Opus 5.5 head launches Sonnet for a multi-file implementation and Haiku for mechanical work.
- Another provider: an Opus 5.5 head launches DeepSeek V4.1 Flash on opencode for a well-specified implementation.
- Name provider and model together on every launch, `--provider <provider-id> --model <model-id>`, such as `--provider opencode --model deepseek-v4.1-flash`.
- Take the exact ids from the provider's own list before the wave; never guess an id and never reuse an id from another provider.
- Confirm the pair with one trivial launch before the wave, and stop the wave when the provider, the model, or the credential fails.
- A failed pair is reported to the user; never fall back to the head's model and never silently switch provider.
- The executor's provider must read the same repository and the same working folder; when it cannot, pick an executor of a provider that can.

## 2. Context economy

Never receive code or command output.
Require a final answer of at most 10 lines, in the context's return card format, and the detail in a report file.
Open the report only to decide, and only the pending and findings sections, by grepping the heading.
Keep every long instruction in a file and the agent prompt short.
Send the agent what to read, in what order, a three-line summary, and the unbreakable rules.
Write once what applies to every agent in the shared context file.
Read code only before writing a brief, in the passage that defines the rule, with the line number.
Delegate broad diagnosis to a fact-finding agent.

## 3. Writing the brief

### Write it as the one who would do it

Write every brief as if you were about to do the task yourself: the intelligence is yours, only the execution is the executor's.
Before writing, solve the task in your head as the doer: where you would look first, what you expect to find, the order you would work in, and how you would know you are done.
Put that plan in the brief's "How I would do it" section: the steps in your order, why each one comes there, and the trap you see at each step.
Name the shortcut you would take and the one you would refuse, such as the obvious fix that breaks the other path.
Say what you would check before trusting your own change, and make that the verification.
Write in the second person, as you would talk to yourself: "open X, confirm Y, then change Z", never "the agent should look into X".
The executor inherits your reasoning, not your context: everything you know and would use goes in the brief or in a file it reads.
Do not hand over a role prompt in place of the plan: "you are a senior engineer" carries no judgment, your steps do.
When you cannot write the approach, you have not decided yet: go back to diagnosis instead of delegating the thinking.

### What every brief carries

Assume the executor does not reason well about what is not written.
Bring the problem with measured evidence, the file, and the function.
Write each item's rule as final testable behavior, with field names, default values, and error codes.
Never write "improve X".
List the acceptance criteria per item, including the hostile case and the case that must not change.
Close the brief with its quality criteria, numbered Q1, Q2, that the head checks by reading only the card and the report, each with the proof it requires.
Say what not to do: files reserved for another agent, forbidden scope, what not to refactor.
Give the verification commands in order.
Define the deliverables and the final answer format, with a line cap and a fixed last line when there is a PR.
Include the escape hatch: if the brief contradicts the code, do what is safe and record the pending item.
Write the contract between two agents that depend on each other in the shared context, with routes, fields, and errors.
Write the decision envelope in the shared context: what the agent decides alone, what makes it stop with a single question, and what it never does.
Do not let implementation ambiguity block: the agent picks the simplest reversible path and records the assumption in the card.

### Build the prompt from the brief

The brief is never sent raw: build it with `python3 scripts/brief.py build <brief> --context <context>`.
The build runs the lint, refuses a brief with ERROR, and writes the `.prompt.md` that attaches `templates/executor-contract.md` and the context before the brief.
The agent receives the `.prompt.md`, not the bare brief.
ERROR blocks the build, so fix the brief; WARN is for the head to judge, not a blocker.
The lint is not a cage: it checks the plan, the criteria, and the return format, and the executor may still change the route, never the final state.

## 4. Waves

1. Gather facts with read-only agents: real flow, ends without delivery, dependencies, and what the tests do not cover.
2. Deliver each fact with file and line and no proposed solution, and decide on top of it.
3. Close the foundation first: what is cross-cutting and the other packages will use.
4. Launch the packages in parallel with disjoint files or functions, declared at the top of the brief.
5. Run the independent verification and then the corrections.
6. Leave the close, with small pending items, a full check, and the PR, to a single agent.
7. Launch in parallel only what does not contend for a file.
8. Sequence what contends, or have the second one do that item last, after bringing the branch.

## 5. Verification by someone who did not write it

Never call it done without independent verification, because every real round found a defect, including in already merged code.
Have the tester test from the outside against the written decision, without seeing the implementer's work.
Forbid the tester from changing the product and ask for a tests-only patch and the scenario, rule, pass or fail table.
Accept a red test caused by a product defect as an expected result.
Split reviewers by theme: security and personal data, and quality and consistency.
Require proof for each finding: a short test or the exact path with file and line.
Ask the reviewer for the table of rule, where the code complies, and whether it complies on every path.
Have the reviewer look for the rule applied on one path and forgotten on the other, and the same thing done twice.
Pin the tester and the reviewer to a commit, not to the tip of a branch that still receives commits.

## 5b. Head quality gate

Judge each criterion of the brief against the evidence in the report, never against the executor's own verdict.
Read only the report section the evidence names, and mark each criterion met, unmet, or unverifiable.
Missing evidence counts as unmet.
Launch a correction agent with `templates/brief-correction.md` for every unmet criterion: name the failed criterion, the evidence that is missing or contradicts, and the required final state, and hand the fixer the same criteria.
Cap corrections at two per item: on the third failure, relaunch that item one tier up, as in section 1, and send it to the user as a pending item when no tier is left.
The head never corrects the defect itself.
The gate covers read-only agents too, such as the fact-finding, tester, and reviewer.
Every card carries a `criteria:` line with one verdict word per criterion, `ok` or `fail`, which is the executor's self-check, and the head's verdict is the one that counts.

## 6. Corrections

Decide the rule for each correction and do not pass on the raw finding.
Split corrections by theme so two agents are not in the same passage.
Have the fixer apply the verifier's test patch as proof.
Invert the test that passes by asserting the wrong behavior before fixing.
Forbid weakening a test and require listing the scenario that changed due to a new rule.
Fix the rule in the next brief and tell the fixer when the defect came from one of your briefs.
Stop at two corrections per item: the third failure goes one tier up or to the user as a pending item, as in section 5b.

## 7. Work that is not lost

Require one commit per item with a push right after, so an agent that gets stuck does not lose what it did.
Relaunch a stuck or interrupted agent with "continue where you left off", pointing to what is already published and with a smaller piece.
Require a non-force push when there are agents working in parallel on the same branch.
Require bringing the branch and keeping both changes when the push is rejected.
Keep context, briefs, reports, and patches in a working folder outside the repository.
Record the round state in persistent memory at each wave: what was launched, what is missing, and where the files are.
Check the real state of branches, PRs, and checks before deciding after any interruption.

## 8. Fixed rules in every brief

Repeat these rules in the context file and point to that file in every brief.
Work only in your own worktree and never touch the user's main checkout.
Do not bring up a shared environment: test with in-memory doubles.
Start with the failing test.
Do not write personal data or secrets in a log, answer, document, or report.
Never print a token.
Write the commit message in the repository's pattern and without a co-author.
Do not merge.

## 9. Documentation and decisions

Have each package write its own decision: context, rules numbered as they ended up in the code, consequences, and reason.
Also ask for the table of what can be adjusted: default, how to change it, and when to revisit.
Have decisions come out in separate files so parallel agents do not conflict.
Have a documentation agent assemble the documents at the end and check every statement against the code.
Treat the code as the truth.

## 10. Each turn

On an agent's notification, read the short answer.
Read only the pending or findings section of the report when there is one.
Decide, launch the next one, and end the turn with one line.
Do not poll in a loop or wait: a delegated agent's completion wakes the session, and section 11 covers the agent launched as a top-level thread.
Send back to the agent any answer over 10 lines or without the card, asking for the format, instead of interpreting it.
Do not redo what you delegated and do not manually check what a checking agent checks.
At the end, summarize what landed with links, what changed in behavior, what depends on the user, and what stayed open.
Say without decoration what was not validated in a real environment.
Record each agent's return with `scripts/report.py`, as in section 12.

## 11. Launching and tracking agents

Launch each agent in its own worktree from the base declared in the context, never in the user's checkout or the main session's.
Pass provider and model explicitly on every launch and inherit neither from the main session.
Confirm the provider and model pair in the provider's own list, and with one trivial launch when the pair is new.
Give the agent the full permission mode (`runtimeMode: "full-access"` in `t3_thread_launch`) so it can return the card to the main session and not stop at an approval request.
In the T3 CLI, `t3 thread start <project> - --worktree <base> --provider <provider-id> --model <model-id> --json` reads the brief from stdin and prints the thread ID as JSON.
The CLI does not set the permission mode, so use `t3_thread_launch` when you need `full-access`.
Record each agent's ID, provider, and model in the working folder on the same turn as the launch, with task, state, and time.
Send the task as "Read and follow <path>.prompt.md" plus the three-line summary, never as the bare brief.
When the head runs in Claude Code, the `hooks/pre_delegate.py` hook blocks the launch when the task names a `.prompt.md` that fails `brief.py check-prompt`, or a `brief*.md` with no built prompt.
Install it in `~/.claude/settings.json` under `PreToolUse`, with matcher `mcp__t3-code__delegate_task` and command `python3 <skill>/hooks/pre_delegate.py`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "mcp__t3-code__delegate_task",
        "hooks": [
          { "type": "command", "command": "python3 <skill>/hooks/pre_delegate.py" }
        ]
      }
    ]
  }
}
```

The escape `[orchestrate:skip-lint <reason>]` in the task is only for a trivial delegation, such as a provider ping.
In a head that is not Claude Code the hook does not run, so build the prompt with `brief.py build` by hand before the launch.
An agent launched as a top-level thread does not wake the main session: it ends every turn by sending the return card to it.
At the start of every turn, check the state of each agent recorded as running and collect what finished without notifying.

## 12. Harness feedback

Harness feedback is always on: every agent reports harness friction in a block, and the main session records the blocks in a local database.
Harness friction is what got in the way of the orchestration itself: an ambiguous brief or context, a missing or broken template, a tool, sandbox, configuration, or output contract.
A product defect and a business question do not become a block: they go in "Findings" and "Pending".
The block format, keys, and rules are in `templates/harness-feedback.md`, and the instruction to the agent comes from the "Harness feedback" section of the context.
The agent never writes the fingerprint: `scripts/report.py` computes it, masks personal data and secrets before truncating, and discards an invalid block without an error.
The block is context, not proof: do not change a task's result because of it.

After each agent finishes, record the return without opening the report:

```
python3 scripts/report.py add-run < run.json
python3 scripts/report.py add-feedback --run <id> --file <report>
```

`run.json` carries at least `role`, `provider`, `model`, and `status`, with the pair chosen in section 1, so the choice of each round stays auditable in `list-runs`.
`run.json` also carries `criteria_met` as `n/m`, the criteria of the quality gate the head marked met over the total, and the field is optional.
`run.json` also carries `item`, `attempt`, and `escalated`: the short label of the work item, the attempt number with `1` for the first try, and whether the item went one tier up, as in section 1.
Record the executor usage in the same call with `--usage-thread <threadId>`:

```
python3 scripts/report.py add-run --usage-thread <threadId> < run.json
```

`--usage-thread` resolves the opencode session behind the T3 thread, opens `opencode.db` read-only, and stores the token counts in `usage_json`.
Run `python3 scripts/usage.py executor --thread <threadId>` to see the same usage before recording it.
Tokens are the primary metric.
The dollar cost of the executor is synthetic when opencode reports zero: `cost_source` says `opencode` or `models.dev@<date>`.
When the source itself fails, the run keeps `cost_source` `not_captured`, and usage is never estimated in silence.
Only usage columns are read, never conversation content.
At the end of each round, run `python3 scripts/report.py leverage --since 30d`.
It prints, per pair of role and model, the runs, the first-pass rate, the average attempts per item, and the escalations, and it is the number that tells whether the table in section 1 is right.
At the end of the round, record the head as a run of role `head`, with the output of `python3 scripts/usage.py head --session <uuid>` under `usage`.
`head_basis` is `transcript` when the Claude Code transcript carries the cost, and `rate-table` otherwise.
Then run `python3 scripts/report.py savings --since 30d --head-model <model>`.
It prints the executor tokens and cost, the counterfactual at the head price, and the head cost.
The counterfactual is what the executor tokens would cost at the head price, and the savings subtract both real costs.
The line says it is an estimate, not realized savings: the head would not spend the same tokens.
Treat the number as a sanity check of the table in section 1, never as a billing figure.

To see the frictions that repeat the most, run `python3 scripts/report.py frictions --since 30d --top 20`.
When you fix a friction, mark it with `python3 scripts/report.py mark-fixed <fingerprint> --ref <PR or commit>`.
The default database is `~/.orchestrate-agents/runs.sqlite`, in a 700 directory and a 600 file.
Review the frictions from time to time: the review is recommended and does not block collection.

To turn it off, set `ORCHESTRATE_HARNESS_FEEDBACK=0` or pass `--no-harness-feedback` to `add-feedback`.
When off, delete the "Harness feedback" section and the `friction` line from the context, and no brief requires the block.
The parser ignores the block, without an error.

## Templates

Use `templates/context.md` for the single round context file.
Use `templates/agent-task.md` for the short prompt sent to each agent, pointing to the built `.prompt.md`.
Use `templates/brief-implementation.md` for the foundation and for the parallel wave packages.
Use `templates/brief-tester.md` for the independent functional verification.
Use `templates/brief-reviewer.md` for the review by theme.
Use `templates/brief-correction.md` for the corrections.
Use `templates/brief-closing-and-pr.md` for the closing agent.
Use `templates/harness-feedback.md` for the harness friction block format.

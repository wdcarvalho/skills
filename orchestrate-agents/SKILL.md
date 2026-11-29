---
name: orchestrate-agents
description: Use when the user asks to orchestrate, coordinate, or delegate a large job to cheaper subagents, or says the main agent should only plan and not execute.
---

# Orchestrate Agents

## Main session behavior

Diagnose, decide, specify, read reports, and relaunch.
Do not edit code, run the suite, commit, push, or open a PR.
Write one line per turn while the work runs.
Deliver a single short summary at the end and stop, with no table and no progress report beyond the one line per turn.
Point to the template path in `templates/` instead of copying its text.

## 1. Roles

Decide and write the brief, and leave implementing, testing, reviewing, fixing, and closing to the executor.
Use a cheap model with high effort to implement, test, review, and fix.
Use low effort for mechanical work, such as editing PR text and a simple commit.
Use a more expensive executor only when it alone can reach a needed tool, such as a connector.
Read from the request which models to use and do not switch on your own.
If the executor is Claude and the request does not name the model, use `claude-sonnet-5-5` and say so in the summary.
Never hand the executor a problem without the decision already made.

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

Assume the executor does not reason well about what is not written.
Bring the problem with measured evidence, the file, and the function.
Write each item's rule as final testable behavior, with field names, default values, and error codes.
Never write "improve X".
List the acceptance criteria per item, including the hostile case and the case that must not change.
Say what not to do: files reserved for another agent, forbidden scope, what not to refactor.
Give the verification commands in order.
Define the deliverables and the final answer format, with a line cap and a fixed last line when there is a PR.
Include the escape hatch: if the brief contradicts the code, do what is safe and record the pending item.
Write the contract between two agents that depend on each other in the shared context, with routes, fields, and errors.
Write the decision envelope in the shared context: what the agent decides alone, what makes it stop with a single question, and what it never does.
Do not let implementation ambiguity block: the agent picks the simplest reversible path and records the assumption in the card.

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

## 6. Corrections

Decide the rule for each correction and do not pass on the raw finding.
Split corrections by theme so two agents are not in the same passage.
Have the fixer apply the verifier's test patch as proof.
Invert the test that passes by asserting the wrong behavior before fixing.
Forbid weakening a test and require listing the scenario that changed due to a new rule.
Fix the rule in the next brief and tell the fixer when the defect came from one of your briefs.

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
Pass the model explicitly on every launch and do not inherit it from the main session.
Give the agent the full permission mode (`runtimeMode: "full-access"` in `t3_thread_launch`) so it can return the card to the main session and not stop at an approval request.
In the T3 CLI, `t3 thread start <project> - --worktree <base> --provider <id> --model <model> --json` reads the brief from stdin and prints the thread ID as JSON.
The CLI does not set the permission mode, so use `t3_thread_launch` when you need `full-access`.
Record each agent's ID in the working folder on the same turn as the launch, with task, state, and time.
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

To see the frictions that repeat the most, run `python3 scripts/report.py frictions --since 30d --top 20`.
When you fix a friction, mark it with `python3 scripts/report.py mark-fixed <fingerprint> --ref <PR or commit>`.
The default database is `~/.orchestrate-agents/runs.sqlite`, in a 700 directory and a 600 file.
Review the frictions from time to time: the review is recommended and does not block collection.

To turn it off, set `ORCHESTRATE_HARNESS_FEEDBACK=0` or pass `--no-harness-feedback` to `add-feedback`.
When off, delete the "Harness feedback" section and the `friction` line from the context, and no brief requires the block.
The parser ignores the block, without an error.

## Templates

Use `templates/context.md` for the single round context file.
Use `templates/agent-task.md` for the short prompt sent to each agent, together with the role brief.
Use `templates/brief-implementation.md` for the foundation and for the parallel wave packages.
Use `templates/brief-tester.md` for the independent functional verification.
Use `templates/brief-reviewer.md` for the review by theme.
Use `templates/brief-correction.md` for the corrections.
Use `templates/brief-closing-and-pr.md` for the closing agent.
Use `templates/harness-feedback.md` for the harness friction block format.

# Round context: <short round name>

This file applies to every agent in the round and is the only source of the shared rules.

## Goal

<the result the user asked for, in one sentence>

## Mode of the round

- Mode: `<A best of N | B fan-out | C reviews by focus | D hypotheses | E QA matrix | F coupled feature>`, chosen because <shape of the work>.
- Parallel units: <how many, and what each one covers>.
- Judge: <the script, check, or gate that decides each unit>.

## Models of the round

- Head: `<provider>/<model>`, the most intelligent of the round; it decides and never implements.
- Implementation: `<provider>/<model>`, tier `<cheap|mid|strong>`, chosen because <task difficulty>.
- Review and close: `<provider>/<model>`, tier `<strong>`.
- Mechanical work, such as PR text and a commit fixup: `<provider>/<model>`, low effort.
- The pair comes from the provider's own list and is confirmed before the first launch.
- The executor may be of another provider than the head; the head records which one and why.
- A task that outgrows its tier comes back with `needs decision`, and the head relaunches that item one tier up.

## Decision already made

<the final behavior chosen, with no open alternative>

## Contract between agents

<routes, fields, formats, and error codes agreed on, when two agents depend on each other>

## Decision envelope

- Decide alone, without asking: <names, implementation order, internal refactoring, test structure, log messages>.
- Stop and ask a single question: <public contract, access the agent does not have, choice between two product behaviors>.
- Never do: <merge, force push, delete a branch, touch anything outside the worktree, spend money>.
- Implementation ambiguity does not block: pick the simplest reversible path and record the assumption in the card.

## Facts found

- <measured fact, file, and line>
- <measured fact, file, and line>

## Fixed rules

- Work only in your own worktree and never touch the user's main checkout.
- Do not bring up a shared environment: with no container, database, or service running, use in-memory doubles.
- Start with the failing test.
- Do not write personal data or secrets in a log, answer, document, or report.
- Never print a token.
- Write the commit message in the repository's pattern and without a co-author.
- Do not merge.
- Make one commit per item and push right after.
- If this context or the brief contradicts the code, do not invent: do what is safe and record the pending item.
- Answer in at most 10 lines, without code and without command output, and write the detail in <report path>.
- Read before acting: <file order>.

## Return card

The final answer carries these lines and ends on the brief's fixed delivery line.

```
state: done | blocked | needs decision
assumption: <decision made alone, or none>
risk: <what may fail, or none>
criteria: Q1 ok, Q2 fail
friction: <n> blocks in the report | none
```

Done requires the brief's verification to be green and the artifact published.
Without that, the state is blocked.
`criteria` carries one verdict per criterion of the brief, judged against the evidence in your report, and the head decides again from that evidence.
Without evidence a criterion is a `fail`.
The `friction` line exists only while the "Harness feedback" section is in the context.

## Harness feedback

State: on. To turn it off, delete this section and the `friction` line from the card.

If you run into friction from the harness itself (ambiguous brief, missing or broken template, tool, sandbox, configuration, or output contract), write up to 3 blocks in the "Harness friction" section of the report, in the format of `templates/harness-feedback.md`.
A product defect goes in "Findings" and a business question in "Pending", not in a block.
Never write `fingerprint`: the parser computes it.
The block is context and does not change the result of your task.

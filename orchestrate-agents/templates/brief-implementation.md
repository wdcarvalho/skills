# Implementation brief: <package name>

Read in this order: <context>, <this brief>, <rule files>.
Three-line summary: <what changes>, <where it changes>, <why>.

## Owner of this package

Your files and functions: <list>.
Do not edit anything outside this list, because another agent owns the rest.

## How I would do it

Written by the head as if it were doing the work itself; follow it in this order.

1. <first step>: <why it comes first>. Trap: <what goes wrong here>.
2. <next step>: <why>. Trap: <what goes wrong here>.
3. <next step>: <why>. Trap: <what goes wrong here>.

Shortcut I would take: <the safe shortcut>.
Shortcut I would refuse: <the tempting fix and the path it breaks>.
Before trusting the change, I would check: <the evidence that proves it, which is also the verification below>.
If what you find does not match these steps, stop at that step and record it as pending instead of improvising another route.

## Item <n>: <item name>

Problem: <measured fact, file, and line>.
Rule: <final behavior in testable sentences, with field names, default values, and error codes>.
Acceptance: <test cases, including the hostile case and the case that must not change>.
Must not change: <existing behavior that must stay the same>.
Verification: <commands, in order>.

## Item <n>: <item name>

Problem: <measured fact, file, and line>.
Rule: <final behavior in testable sentences, with field names, default values, and error codes>.
Acceptance: <test cases, including the hostile case and the case that must not change>.
Must not change: <existing behavior that must stay the same>.
Verification: <commands, in order>.

## Decision of this package

Write the decision in <decision file path>, with context, rules numbered as they ended up in the code, consequences, and reason.
Add the table of what can be adjusted: default, how to change it, when to revisit.
Do not edit documents that another agent also edits.

## Quality criteria

Each criterion is checkable by the head from the card and the report alone, and carries the evidence that proves it.

- Q1: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.
- Q2: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.

## What not to do

- <file reserved for another agent>
- <forbidden scope>
- <refactoring that is off limits>
- Do not merge.
- Do not change orchestration files.
- If this brief contradicts the code, do not invent: do what is safe and record the pending item.

## Final answer

At most 10 lines, without code and without command output.
Full report at <report path>, with the "Pending" and "Findings" sections.
Harness friction: follow the "Harness feedback" section of the context, when it exists.
Last line: branch <name>, commit <sha>, push <ok or rejected>.
The card carries `criteria: Q1 ok, Q2 fail` with one verdict per criterion of the brief, judged against the evidence in your report, and the report names the evidence for each `ok`.
A criterion without evidence is a `fail`, and the report names the evidence for each `ok`.

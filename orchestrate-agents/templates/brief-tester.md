# Independent tester brief: <package name>

Work on commit <sha>, which no longer receives commits.
Read in this order: <context>, <written decision>, <this brief>.
Do not read the implementer's work and do not ask them what to do.
Test from the outside, against the written decision, not against the code.

## What to test

- <rule 1: input, expected output, and error code>
- <rule 2: input, expected output, and error code>
- Hostile case: <input and boundary condition>.
- Case that must not change: <existing behavior>.

## How I would break it

Written by the head as if it were testing this itself, from the decision and not from the code.

1. <first attack>: <why this is where it breaks first>.
2. <next attack>: <why>.

Shortcut I would refuse: <the test that passes by mirroring the implementation instead of the rule>.

## Quality criteria

Each criterion is checkable by the head from the card and the report alone, and carries the evidence that proves it.

- Q1: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.
- Q2: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.

## Limits

- Do not change the product, neither code nor configuration.
- Deliver only a test patch at <patch path>.
- Do not write personal data or secrets in a test, log, or report.
- Never print a token.
- If the written decision contradicts the code, do not invent: record the divergence and test what the decision requires.
- Do not merge.

## Delivery

Table with scenario, rule, pass or fail, for each case.
List the red test caused by a product defect as an expected result, not as your error.
Full report at <report path>, with the "Pending" and "Findings" sections.
Harness friction: follow the "Harness feedback" section of the context, when it exists.
Final answer in at most 10 lines and, on the last one, the patch path and the failure count.
The card carries `criteria: Q1 ok, Q2 fail` with one verdict per criterion of the brief, judged against the evidence in your report, and the report names the evidence for each `ok`.

# Correction brief: <theme>

Fix on top of commit <sha>, bringing the branch before you start.
Read in this order: <context>, <list of findings with the decided rule>, <this brief>.
Your files: <list>.
Do not touch a file owned by another fixer working on the same theme next to you.

## Findings and decided rule

- Finding <n>: <proof, file, and line>.
  Rule: <required final behavior>.
  Acceptance: <test that proves the fix>.
- Finding <n>: <proof, file, and line>.
  Rule: <required final behavior>.
  Acceptance: <test that proves the fix>.

## Correction gate

- Failed criterion: <Qn of the brief, and the verdict the head gave>.
- Missing or contradicting evidence: <what the report lacked, or the output that proves the criterion failed>.
- Required final state: <the behavior the fix must produce, written as the final testable behavior and not as the raw finding>.

## How I would do it

Written by the head as if it were fixing this itself; follow it in this order.

1. Apply the verifier's test patch at <patch path> and run it.
2. Invert the test that passes by asserting the wrong behavior, before fixing the product.
3. Fix the product until the test is green: <where I would make the change and why there>. Trap: <the fix that silences the test without honoring the rule>.
4. Run the full verification: <commands, in order>.

Before trusting the fix, I would check: <the other path where the same rule must hold>.

## Quality criteria

The same criteria the head used to reopen this item, one verdict per criterion in the card.

- Q1: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.
- Q2: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.

## Limits

- Do not weaken a test: removing an assertion, loosening an expectation, or marking a test as skipped is forbidden.
- Adjust the scenario that changed due to a new rule and list that adjustment in the answer.
- Do not refactor outside the finding's scope.
- Do not write personal data or secrets in a log, answer, or report.
- Never print a token.
- Make one commit per item and push without force.
- Do not merge.

## Delivery

Full report at <report path>, with the "Pending" and "Findings" sections.
Harness friction: follow the "Harness feedback" section of the context, when it exists.
Final answer in at most 10 lines and, on the last one, branch <name>, commit <sha>, push <ok or rejected>.
The card carries `criteria: Q1 ok, Q2 fail` with one verdict per criterion of the brief, judged against the evidence in your report, and the report names the evidence for each `ok`.

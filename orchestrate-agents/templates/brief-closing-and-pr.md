# Closing and PR brief: <delivery name>

You are the only closing agent and you answer for everything that goes into the PR.
Read in this order: <context>, <every brief and report from the round>, <this brief>.

## How I would do it

Written by the head as if it were doing the close itself; follow it in this order.

1. <first step>: <why it comes first>. Trap: <what goes wrong here>.
2. <next step>: <why>. Trap: <what goes wrong here>.
3. <next step>: <why>. Trap: <what goes wrong here>.

Shortcut I would take: <the safe shortcut>.
Shortcut I would refuse: <the tempting fix and the path it breaks>.
Before trusting the change, I would check: <the evidence that proves it, which is also the verification below>.
If what you find does not match these steps, stop at that step and record it as pending instead of improvising another route.

## Before opening the PR

- Bring the branch and check that it is up to date with the base <base>.
- Run the full verification: <commands, in order>.
- Check every statement in the decision documents against the code, because the code is the truth.
- Fix any document divergence in the document itself.
- Close the small pending items listed in <pending path>.
- Assemble the final documents from the separate decision files, without losing an item.

Where I, the head, expect this close to break, checked first: <the seam between packages most likely to diverge, and why>.

## The PR

- Commit what changed in the close, push without force, and open the PR to <base>.
- Title in the repository's pattern: <pattern>.
- Description with what changed in behavior, what depends on the user, and what stayed open.
- Say in the text what was not validated in a real environment.
- Link issue <reference> when the repository requires it.
- No personal data, secret, or token in the title, the body, or the attachments.

## Quality criteria

The same criteria the head used to reopen this item, one verdict per criterion in the card.

- Q1: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.
- Q2: <criterion> - evidence: <file:line, command and short output, screen or URL, artifact path>.

## Limits

- Do not merge.
- Do not force push.
- Do not widen the scope: a large pending item becomes an open item, not a last-minute fix.
- Do not write personal data or secrets in a log, answer, or report.
- Never print a token.
- If something contradicts the code, do not invent: do what is safe and record the pending item.

## Delivery

Full report at <report path>, with the "Pending" and "Findings" sections.
Harness friction: follow the "Harness feedback" section of the context, when it exists, and write the blocks in the report before opening the PR.
Final answer in at most 10 lines.
Last line: PR URL, head <sha>, checks and reviews <state>.
The card carries `criteria: Q1 ok, Q2 fail` with one verdict per criterion of the brief, judged against the evidence in your report, and the report names the evidence for each `ok`.

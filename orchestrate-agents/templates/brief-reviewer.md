# Reviewer brief: <theme>

Work on commit <sha>, which no longer receives commits.
Read in this order: <context>, <written decision>, <this brief>.
Only read and report: do not change code, test, configuration, or document.

## Theme

<theme: security and personal data, or quality and consistency>
Rules of the theme that need proof:
- <rule 1>
- <rule 2>

## What to hunt for

- The rule applied on one path and forgotten on the other, when several agents wrote in parallel.
- The same thing done twice, in different places.
- <specific risk of the theme, with the file and the function to look at>
- <input surface that arrives without validation>

## How I would review it

Written by the head as if it were reviewing this itself; follow it in this order.

1. <where I would look first>: <why the defect is most likely there>.
2. <next place>: <why>.

Signal that would make me dig deeper: <the smell that usually hides a defect in this change>.

## Required proof

Every finding needs proof: a short test or the exact path with file and line.
Without proof, do not report.
Build the rule, where the code complies, complies on every path table.
Mark each path as covered, uncovered, or not applicable.

## Limits

- Do not write personal data or secrets in the report.
- Never print a token.
- If the written decision contradicts the code, do not invent: record the divergence.
- Do not merge.

## Delivery

Full report at <report path>, with the "Pending" and "Findings" sections.
Harness friction: follow the "Harness feedback" section of the context, when it exists.
Final answer in at most 10 lines and, on the last one, the count of findings by severity.

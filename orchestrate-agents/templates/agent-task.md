# Task: <agent role>

The task sent is one line: "Read and follow <brief path>.prompt.md", plus the three-line summary below.
The `.prompt.md` already carries the executor contract, the context, and the brief, built by `scripts/brief.py build`.

Three-line summary: <what changes>, <where it changes>, <why>.

Full report at <report path>.

## Rules that must not be broken

- Work only in your own worktree and never touch the user's main checkout.
- Do not bring up a shared environment: with no container, database, or service running, use in-memory doubles.
- Start with the failing test.
- Do not write personal data or secrets in a log, answer, document, or report.
- Never print a token.
- Write the commit message in the repository's pattern and without a co-author.
- Do not merge.
- Make one commit per item and push right after.
- Do not edit anything outside the files declared in the brief.
- Follow the brief's "How I would do it" steps in order: they are the head's own plan, so do not swap them for another route.
- If the brief contradicts the code, do not invent: do what is safe and record the pending item.
- If the task needs more than your model or your tools can do, stop with `needs decision` in one line instead of guessing.

## Final answer

Answer in at most 10 lines, without code and without command output, in the context's return card.
Write the detail in the report, with the "Pending" and "Findings" sections always present.
Close the card with the `criteria` line, `criteria: Q1 ok, Q2 fail`, with one verdict per criterion of the brief, judged against the evidence in your report.
If the context has the "Harness feedback" section, record the harness friction in the report, in the "Harness friction" section, as in `templates/harness-feedback.md`, and close the card with the `friction` line.
Last line: <fixed format, for example: branch <name>, commit <sha>, push ok>.

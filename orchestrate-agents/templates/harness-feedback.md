# Harness feedback

Use this block to report harness friction: what in the orchestration itself got in the way of your work.
The block is context for improving the skill, not proof, and it does not change the result of your task.

## When to write a block

Write a block when the friction comes from the harness:

- an ambiguous or contradictory brief or context, or one missing the data the task asked for;
- a template that is missing, broken, or carries an instruction that does not apply;
- a tool, sandbox, or configuration that got stuck or forced a workaround;
- an output contract (card, last line, line cap) that is impossible to meet as written.

Do not write a block for:

- a product defect: it goes in the report's "Findings";
- a business or rule question: it goes in "Pending" or in the decision envelope's single question.

## Format

Plain text, one key per line, at most 3 blocks.
The blocks go at the end of the report, in the "Harness friction" section.
In the final answer, write only the line `friction: <n> blocks in the report` or `friction: none`.

```
HARNESS_FEEDBACK
target: skill|template|tool|sandbox|config|output-contract|other
ref: <file or name, optional>
obstacle: <required, no personal data, secret, or log excerpt>
workaround: <optional, empty if blocked>
severity: blocked|costly-workaround|cheap-workaround
END_HARNESS_FEEDBACK
```

## Fields

| Key | Rule |
|---|---|
| `target` | One of: `skill`, `template`, `tool`, `sandbox`, `config`, `output-contract`, `other`. |
| `ref` | File or name of what caused the friction. Optional, up to 120 characters. |
| `obstacle` | What got in the way, in one sentence. Required, up to 300 characters. |
| `workaround` | What you did to keep going. Optional, empty if blocked. Up to 300 characters. |
| `severity` | `blocked` if you could not keep going, `costly-workaround` if the workaround cost time or risk, `cheap-workaround` if it was trivial. |

## Rules

- Never write `fingerprint`: the parser computes it.
- Never write personal data, secrets, tokens, or a log excerpt in any key.
- Describe the obstacle so that the same friction, in another round, produces the same text: no line number, measured time, or worktree path.
- A block with a `target` or `severity` outside the list, or without `obstacle`, is discarded whole.
- The skill can start ignoring the block: with `ORCHESTRATE_HARNESS_FEEDBACK=0` the context does not ask for the block and the parser records nothing.

## Example

```
HARNESS_FEEDBACK
target: template
ref: templates/brief-closing-and-pr.md
obstacle: the brief asks for the PR URL on the last line, but does not say which format to use when the PR already exists
workaround: I updated the existing PR and used the same format as the last line
severity: cheap-workaround
END_HARNESS_FEEDBACK
```

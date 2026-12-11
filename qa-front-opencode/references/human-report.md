# Human report (optional)

Only generate it when the person asked for it.
Write it from `report.json`, without adding any new fact.
Short, with little text and one image per problem.
Each sentence on its own line.
Notion-compatible.

Never include a screenshot with visible personal data unless it is cropped or blacked out.
If the screenshot only works with the data showing, describe the problem in text and leave the image out.

## Template

```markdown
# QA: <screen name>

**Verdict:** failed | passed | inconclusive
**Environment:** <local or HML> · **Date:** <YYYY-MM-DD> · **Viewport:** <width x height>
**Result:** <N> features tested, <N> ok, <N> with a problem, <N> blocked

## Problems

### 1. <short title> (<severity>)

![<short image description>](evidence/issue-001-result.png)

- **Expected:** <one line>
- **Happened:** <one line>
- **How to repeat:** <steps on one line, separated by ">">

### 2. ...

## Not tested

- <feature>: <reason in a few words>

## For whoever will fix it

Full report for agents in `report.json`.
```

## Rules

- Sort from most to least severe.
- At most one image per problem.
- No testing jargon: no `confidence`, `schema` or internal id, other than the problem number.
- An `intermittent` problem goes in with its rate ("happened in 2 of 3 attempts").
- A `seen-once` problem goes under "Not confirmed".

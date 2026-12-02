#!/usr/bin/env python3
"""Claude Code PreToolUse hook: refuse a delegation whose brief is not a built prompt.

The hook reads the hook JSON from stdin and the delegated task from `tool_input.task`.
A task that names a `.prompt.md` is checked with `brief.py check-prompt`.
A task that names a `brief*.md` and no `.prompt.md` is refused, pointing to `brief.py build`.
Every other task passes, so a delegation outside the skill is never touched.
"""

import json
import os
import re
import sys

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(SKILL_ROOT, "scripts")

SKIP_MARKER = "[orchestrate:skip-lint"
PROMPT_SUFFIX = ".prompt.md"
MARKDOWN_SUFFIX = ".md"
BRIEF_PREFIX = "brief"
TRAILING = ".,;:)]}>'\"`*"

PATH_RE = re.compile(r"[^\s`'\"]+\.md\b")


def read_task(raw):
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    task = tool_input.get("task")
    return task if isinstance(task, str) else None


def referenced_paths(task, suffix):
    found = []
    for match in PATH_RE.finditer(task):
        token = match.group(0).rstrip(TRAILING)
        if token.endswith(suffix) and token not in found:
            found.append(token)
    return found


def brief_paths(task):
    return [
        token
        for token in referenced_paths(task, MARKDOWN_SUFFIX)
        if os.path.basename(token).startswith(BRIEF_PREFIX)
        and not token.endswith(PROMPT_SUFFIX)
    ]


def load_brief():
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    try:
        import brief
    except Exception:
        return None
    return brief


def probe(prompt_path, module):
    if not os.path.isfile(prompt_path):
        return f"{prompt_path}: file not found, rebuild it with brief.py build"
    try:
        findings = module.check_prompt(prompt_path)
    except OSError as error:
        return f"{prompt_path}: {error}"
    if not findings:
        return None
    return f"{prompt_path}: " + "; ".join(finding.render() for finding in findings)


def main(stdin=None, stderr=None):
    stderr = stderr or sys.stderr
    try:
        raw = (stdin or sys.stdin).read()
    except (OSError, UnicodeDecodeError):
        return 0
    task = read_task(raw)
    if task is None or SKIP_MARKER in task:
        return 0
    prompts = referenced_paths(task, PROMPT_SUFFIX)
    if not prompts:
        briefs = brief_paths(task)
        if not briefs:
            return 0
        print(
            f"orchestrate-agents: {briefs[0]} is a brief, not a built prompt; run"
            " 'python3 scripts/brief.py build <brief>' and delegate the .prompt.md it writes",
            file=stderr,
        )
        return 2
    module = load_brief()
    if module is None:
        print("orchestrate-agents: brief.py unavailable, prompt check skipped", file=stderr)
        return 0
    problems = [problem for problem in (probe(prompt, module) for prompt in prompts) if problem]
    if not problems:
        return 0
    for problem in problems:
        print(f"orchestrate-agents: {problem}", file=stderr)
    print(
        "orchestrate-agents: fix it with 'python3 scripts/brief.py build <brief>', or add"
        f" {SKIP_MARKER} <reason>] for a trivial task",
        file=stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())

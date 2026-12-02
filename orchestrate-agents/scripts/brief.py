#!/usr/bin/env python3
"""Lint an orchestrate-agents brief, build the agent prompt, and check a built prompt."""

import argparse
import hashlib
import os
import re
import sys
from typing import NamedTuple

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACT_PATH = os.path.join(SKILL_ROOT, "templates", "executor-contract.md")

PROMPT_MARKER = "<!-- orchestrate-agents:prompt brief-sha256={digest} -->"
BRIEF_MARKER = "<!-- orchestrate-agents:brief -->"
PROMPT_MARKER_RE = re.compile(
    r"^<!--\s*orchestrate-agents:prompt\s+brief-sha256=([0-9a-f]{64})\s*-->$", re.MULTILINE
)

HEADING_RE = re.compile(r"^(#{2,6})\s+(.*\S)\s*$")
NUMBERED_STEP_RE = re.compile(r"^\s*\d+\.\s+\S")
FENCE_RE = re.compile(r"^\s*```")
Q_ITEM_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?`{0,2}\*{0,2}\s*Q\s*(\d+)\s*\*{0,2}`{0,2}\s*:",
    re.IGNORECASE,
)
EVIDENCE_RE = re.compile(r"\bevidence\s*:|evid[eê]ncia\s*:", re.IGNORECASE)
CRITERIA_LINE_RE = re.compile(r"criteria\s*:", re.IGNORECASE)
CARD_RE = re.compile(r"\bcard\b|\bretorno\b", re.IGNORECASE)
COMMAND_RE = re.compile(
    r"^\s*(?:\$\s*)?(?:sudo\s+|env\s+\S+=\S+\s+)*(?:cd|git|gh|python3?|pip3?|npm|yarn|pnpm|"
    r"node|npx|make|pytest|go|cargo|mvn|gradle|bash|sh|curl|docker|poetry|uv|ruff|brew|apt)\b",
    re.MULTILINE,
)
VAGUE_RE = re.compile(
    r"\b(?:improve|ensure|adequate|properly|melhorar|garantir|adequado)\b|"
    r"verificar se est[áa] ok",
    re.IGNORECASE,
)

# Headings are matched by prefix so that role variants and the language of the round both pass.
PLAN_HEADINGS = (
    "how i would",
    "how i'd",
    "how i plan",
    "what i would do",
    "como eu faria",
    "como eu vou fazer",
)
CRITERIA_HEADINGS = ("quality criteria", "criterios de qualidade", "critérios de qualidade")
DO_NOT_HEADINGS = (
    "do not",
    "don't",
    "what not to do",
    "limits",
    "forbidden",
    "nao faca",
    "não faça",
    "nao faca",
    "limites",
)
MAX_PLAN_STEPS = 10
MIN_PLAN_STEPS = 2


class Finding(NamedTuple):
    level: str
    rule: str
    detail: str

    def render(self) -> str:
        return f"{self.level}: {self.rule}: {self.detail}"


class BriefErrors(Exception):
    """A brief with ERROR findings cannot be built."""

    def __init__(self, findings):
        super().__init__("brief has errors")
        self.findings = findings


class PromptResult(NamedTuple):
    path: str
    digest: str
    findings: list


def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def write_text(path, text):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def normalize_title(title):
    return title.replace("*", "").replace("`", "").replace("_", "").strip().casefold()


def heading_indexes(lines):
    indexes = []
    in_fence = False
    for index, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match:
            indexes.append((index, len(match.group(1)), match.group(2)))
    return indexes


def split_sections(text):
    lines = text.splitlines()
    headings = heading_indexes(lines)
    sections = []
    for position, (index, level, title) in enumerate(headings):
        end = len(lines)
        for next_index, next_level, _ in headings[position + 1:]:
            if next_level <= level:
                end = next_index
                break
        sections.append((title, lines[index + 1:end]))
    return sections


def unfenced_lines(lines):
    clean = []
    in_fence = False
    for line in lines:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            clean.append(line)
    return clean


def code_blocks(text):
    blocks = []
    current = None
    for line in text.splitlines():
        if FENCE_RE.match(line):
            if current is None:
                current = []
            else:
                blocks.append("\n".join(current))
                current = None
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        blocks.append("\n".join(current))
    return blocks


def find_section(sections, prefixes):
    for title, body in sections:
        normalized = normalize_title(title)
        if normalized.startswith(prefixes):
            return title, body
    return None


def count_steps(body):
    return sum(1 for line in unfenced_lines(body) if NUMBERED_STEP_RE.match(line))


def criteria_items(body):
    items = []
    label = None
    chunk = []
    for line in unfenced_lines(body):
        match = Q_ITEM_RE.match(line)
        if match:
            if label is not None:
                items.append((label, "\n".join(chunk)))
            label = f"Q{match.group(1)}"
            chunk = [line]
            continue
        if label is not None:
            chunk.append(line)
    if label is not None:
        items.append((label, "\n".join(chunk)))
    return items


def lint_plan(sections):
    found = find_section(sections, PLAN_HEADINGS)
    if not found:
        return [
            Finding(
                "ERROR",
                "plan",
                "missing plan section, use ## How I would do it with at least "
                f"{MIN_PLAN_STEPS} numbered steps",
            )
        ]
    title, body = found
    steps = count_steps(body)
    if steps < MIN_PLAN_STEPS:
        return [
            Finding(
                "ERROR",
                "plan",
                f"the plan in {title!r} has {steps} numbered step(s), needs at least {MIN_PLAN_STEPS}",
            )
        ]
    if steps > MAX_PLAN_STEPS:
        return [Finding("WARN", "plan-length", f"the plan has {steps} steps, more than {MAX_PLAN_STEPS}")]
    return []


def lint_criteria(sections):
    found = find_section(sections, CRITERIA_HEADINGS)
    if not found:
        return [Finding("ERROR", "quality-criteria", "missing ## Quality criteria section")]
    title, body = found
    items = criteria_items(body)
    if not items:
        return [Finding("ERROR", "quality-criteria", f"no Qn item in {title!r}")]
    findings = []
    for label, chunk in items:
        if not EVIDENCE_RE.search(chunk):
            findings.append(
                Finding("ERROR", "quality-criteria", f"{label} has no evidence:, missing evidence counts as unmet")
            )
    return findings


def lint_return_format(text):
    for block in code_blocks(text):
        if CRITERIA_LINE_RE.search(block):
            return []
    if CARD_RE.search(text):
        return []
    return [
        Finding(
            "ERROR",
            "return-format",
            "missing the return format, add a criteria: line in a block or name the card",
        )
    ]


def lint_do_not(sections):
    if find_section(sections, DO_NOT_HEADINGS):
        return []
    return [Finding("WARN", "do-not", "missing a ## What not to do section")]


def lint_verification(text):
    for block in code_blocks(text):
        if COMMAND_RE.search(block):
            return []
    return [Finding("WARN", "verification", "no command in a code block, the verification is not runnable")]


def lint_vague_words(text):
    findings = []
    seen = set()
    for number, line in enumerate(text.splitlines(), start=1):
        for match in VAGUE_RE.finditer(line):
            word = match.group(0).casefold()
            key = (number, word)
            if key in seen:
                continue
            seen.add(key)
            findings.append(Finding("WARN", "vague-word", f"line {number}: {match.group(0)!r} is not testable"))
    return findings


def lint_text(text):
    sections = split_sections(text)
    findings = []
    findings.extend(lint_plan(sections))
    findings.extend(lint_criteria(sections))
    findings.extend(lint_return_format(text))
    findings.extend(lint_do_not(sections))
    findings.extend(lint_verification(text))
    findings.extend(lint_vague_words(text))
    return findings


def has_errors(findings):
    return any(finding.level == "ERROR" for finding in findings)


def default_prompt_path(brief_path):
    return os.path.splitext(brief_path)[0] + ".prompt.md"


def build(brief_path, context_path=None, out_path=None):
    brief = read_text(brief_path)
    findings = lint_text(brief)
    if has_errors(findings):
        raise BriefErrors(findings)
    context = read_text(context_path) if context_path else ""
    contract = read_text(CONTRACT_PATH)
    digest = hashlib.sha256(brief.encode("utf-8")).hexdigest()
    parts = [PROMPT_MARKER.format(digest=digest), contract.strip("\n")]
    if context:
        parts.append(context.strip("\n"))
    parts.append(BRIEF_MARKER)
    parts.append(brief.strip("\n"))
    target = out_path or default_prompt_path(brief_path)
    write_text(target, "\n\n".join(parts) + "\n")
    return PromptResult(path=target, digest=digest, findings=findings)


def compact(text):
    return " ".join(text.split())


def check_prompt(prompt_path, contract_path=CONTRACT_PATH):
    text = read_text(prompt_path)
    reasons = []
    if not PROMPT_MARKER_RE.search(text):
        return [Finding("ERROR", "marker", "missing the prompt marker line at the top")]
    if BRIEF_MARKER not in text:
        return [Finding("ERROR", "marker", f"missing the {BRIEF_MARKER} line before the brief")]
    contract = read_text(contract_path)
    if compact(contract) not in compact(text):
        reasons.append(Finding("ERROR", "contract", "the executor contract is not in the prompt"))
    body = text.split(BRIEF_MARKER, 1)[1]
    reasons.extend(finding for finding in lint_text(body) if finding.level == "ERROR")
    return reasons


def print_findings(findings, stream=sys.stdout):
    for finding in findings:
        print(finding.render(), file=stream)


def run(argv):
    parser = argparse.ArgumentParser(prog="brief.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    lint_parser = commands.add_parser("lint", help="report brief findings")
    lint_parser.add_argument("brief")

    build_parser = commands.add_parser("build", help="write the agent prompt for a brief")
    build_parser.add_argument("brief")
    build_parser.add_argument("--context")
    build_parser.add_argument("--out")

    check_parser = commands.add_parser("check-prompt", help="check a built prompt")
    check_parser.add_argument("prompt")

    args = parser.parse_args(argv)

    if args.command == "lint":
        findings = lint_text(read_text(args.brief))
        print_findings(findings)
        return 1 if has_errors(findings) else 0

    if args.command == "build":
        try:
            result = build(args.brief, args.context, args.out)
        except BriefErrors as error:
            print_findings(error.findings)
            return 1
        print(result.path)
        return 0

    reasons = check_prompt(args.prompt)
    if reasons:
        print_findings(reasons, sys.stderr)
        return 1
    return 0


def main(argv=None):
    try:
        return run(argv)
    except OSError as error:
        print(f"ERROR: io: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

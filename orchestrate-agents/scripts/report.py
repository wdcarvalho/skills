#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import sqlite3
import string
import sys
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone

import usage

DEFAULT_DB = os.path.join("~", ".orchestrate-agents", "runs.sqlite")
ENV_FLAG = "ORCHESTRATE_HARNESS_FEEDBACK"
LEGACY_ENV_FLAG = "ORQUESTRAR_HARNESS_FEEDBACK"

TARGETS = ("skill", "template", "tool", "sandbox", "config", "output-contract", "other")
SEVERITIES = ("blocked", "costly-workaround", "cheap-workaround")
SEVERITY_WEIGHT = {"blocked": 3, "costly-workaround": 2, "cheap-workaround": 1}

OPEN_MARK = "HARNESS_FEEDBACK"
CLOSE_MARK = "END_HARNESS_FEEDBACK"
MAX_BLOCKS = 3
LIMIT_TEXT = 300
LIMIT_REF = 120
FINGERPRINT_SIZE = 12
KEYS = frozenset(("target", "ref", "obstacle", "workaround", "severity"))
STRIP_CHARS = "*_`~" + string.whitespace

RUN_FIELDS = (
    "parent_run", "role", "provider", "model", "task", "repo", "branch", "base", "commit_sha",
    "pr_url", "status", "criteria_met", "item", "attempt", "escalated", "summary", "assumptions",
    "workarounds", "verification", "pending", "raw_report", "usage_json",
)
MASKED_RUN_FIELDS = (
    "task", "summary", "assumptions", "workarounds", "verification", "pending", "raw_report", "item",
)
INTEGER_RUN_FIELDS = ("attempt",)
BOOLEAN_RUN_FIELDS = ("escalated",)

MARKERS = {
    "email": "[email omitted]",
    "cnpj": "[CNPJ omitted]",
    "cpf": "[CPF omitted]",
    "card": "[card omitted]",
    "phone": "[phone omitted]",
    "bank": "[bank details omitted]",
    "secret": "[secret omitted]",
}

# Quantifiers are always bounded: with a loose `+`, a long line without "@" would make the regex cost O(n^2).
PERSONAL_DATA = (
    (re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}"), MARKERS["email"]),
    (re.compile(r"\b\d{2}[.-]?\d{3}[.-]?\d{3}[/.-]?\d{4}[.-]?\d{2}\b"), MARKERS["cnpj"]),
    (re.compile(r"\b\d{3}[.-]?\d{3}[.-]?\d{3}[.-]?\d{2}\b"), MARKERS["cpf"]),
    (re.compile(r"\b(?:(?:\d{4}[ -]){4}\d{1,3}|(?:\d{4}[ -]){3}\d{1,4})\b"), MARKERS["card"]),
    (re.compile(r"(?:\+55\s?)?\(\d{2}\)\s?9?\d{4}-?\d{4}\b"), MARKERS["phone"]),
    (re.compile(r"(?:\+55[ -]?)?\b[1-9]{2}[ -]?9?\d{4}[ -]?\d{4}\b"), MARKERS["phone"]),
    (re.compile(r"\b9\d{4}-\d{4}\b"), MARKERS["phone"]),
    (
        re.compile(
            r"\b(?:agência|agencia|ag\.|conta|c/c|cc|account|acct)[ \t]{0,2}"
            r"(?:(?::|nº|no\.)[ \t]{0,2})?\d{1,8}(?:-[\dXx])?\b",
            re.IGNORECASE,
        ),
        MARKERS["bank"],
    ),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), MARKERS["secret"]),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), MARKERS["secret"]),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), MARKERS["secret"]),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), MARKERS["secret"]),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), MARKERS["secret"]),
    (re.compile(r"\blin_api_[A-Za-z0-9]{20,}"), MARKERS["secret"]),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{16,}=*", re.IGNORECASE), "Bearer " + MARKERS["secret"]),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), MARKERS["secret"]),
)

# UUIDs and full SHAs stay out of the mask: corrupting them breaks the link between run, branch, and PR.
IDENTIFIER = re.compile(
    r"(\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\b[0-9a-f]{40}\b)",
    re.IGNORECASE,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    parent_run TEXT,
    role TEXT,
    provider TEXT,
    model TEXT,
    task TEXT,
    repo TEXT,
    branch TEXT,
    base TEXT,
    commit_sha TEXT,
    pr_url TEXT,
    status TEXT,
    criteria_met TEXT,
    item TEXT,
    attempt INTEGER,
    escalated INTEGER,
    summary TEXT,
    assumptions TEXT,
    workarounds TEXT,
    verification TEXT,
    pending TEXT,
    raw_report TEXT,
    usage_json TEXT
);
CREATE TABLE IF NOT EXISTS harness_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id),
    created_at TEXT NOT NULL,
    role TEXT,
    provider TEXT,
    model TEXT,
    repo TEXT,
    target TEXT NOT NULL,
    ref TEXT,
    obstacle TEXT NOT NULL,
    workaround TEXT,
    severity TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    raw_block TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    fix_ref TEXT
);
CREATE INDEX IF NOT EXISTS idx_harness_feedback_fingerprint ON harness_feedback(fingerprint);
CREATE INDEX IF NOT EXISTS idx_harness_feedback_created_at ON harness_feedback(created_at);
CREATE INDEX IF NOT EXISTS idx_harness_feedback_status ON harness_feedback(status);
"""


def harness_feedback_enabled(environ=None):
    environ = os.environ if environ is None else environ
    value = environ.get(ENV_FLAG)
    if value is None:
        value = environ.get(LEGACY_ENV_FLAG, "1")
    return str(value).strip().lower() not in ("0", "false", "off", "no")


def mask(text):
    parts = IDENTIFIER.split(text)
    for index in range(0, len(parts), 2):
        for pattern, replacement in PERSONAL_DATA:
            parts[index] = pattern.sub(replacement, parts[index])
    return "".join(parts)


def cut_outside_marker(text):
    start = text.rfind("[")
    if start < 0:
        return text
    rest = text[start:]
    for marker in MARKERS.values():
        if len(rest) < len(marker) and marker.startswith(rest):
            return text[:start].strip()
    return text


def truncate(text, limit):
    if len(text) <= limit:
        return text
    return cut_outside_marker(text[:limit])


def normalize(text):
    decomposed = unicodedata.normalize("NFD", text)
    plain = "".join(ch for ch in decomposed if not unicodedata.category(ch).startswith("M")).lower()
    plain = re.sub(r"[0-9]+", "#", plain)
    plain = re.sub(r"[^a-z#]+", " ", plain)
    plain = re.sub(r"\s*#\s*", "#", plain)
    return plain.strip()


def fingerprint(target, ref, obstacle):
    digest = hashlib.sha256(f"{target}|{normalize(ref)}|{normalize(obstacle)}".encode("utf-8")).hexdigest()
    return digest[:FINGERPRINT_SIZE]


def _marker_of(line):
    return line.strip().strip(STRIP_CHARS).upper()


def _read_fields(lines):
    fields = {}
    for line in lines:
        cut = line.find(":")
        if cut < 0:
            continue
        key = line[:cut].strip().lower()
        if key not in KEYS or key in fields:
            continue
        fields[key] = line[cut + 1:].strip()
    return fields


def _render_block(target, ref, obstacle, workaround, severity):
    lines = [OPEN_MARK, f"target: {target}"]
    if ref:
        lines.append(f"ref: {ref}")
    lines.append(f"obstacle: {obstacle}")
    if workaround:
        lines.append(f"workaround: {workaround}")
    lines.extend((f"severity: {severity}", CLOSE_MARK))
    return "\n".join(lines)


def _build(lines):
    fields = _read_fields(lines)
    target = fields.get("target", "").strip().lower()
    severity = fields.get("severity", "").strip().lower()
    raw_obstacle = fields.get("obstacle", "")
    if target not in TARGETS or severity not in SEVERITIES or raw_obstacle == "":
        return None
    ref = truncate(mask(fields.get("ref", "")), LIMIT_REF)
    obstacle = truncate(mask(raw_obstacle), LIMIT_TEXT)
    workaround = truncate(mask(fields.get("workaround", "")), LIMIT_TEXT)
    return {
        "target": target,
        "ref": ref,
        "obstacle": obstacle,
        "workaround": workaround,
        "severity": severity,
        "fingerprint": fingerprint(target, ref, obstacle),
        "raw_block": _render_block(target, ref, obstacle, workaround, severity),
    }


def _parse(text):
    if not isinstance(text, str):
        return []
    items = []
    lines = None
    for line in text.splitlines():
        marker = _marker_of(line)
        if marker == OPEN_MARK:
            lines = []
            continue
        if marker == CLOSE_MARK:
            if lines is None:
                continue
            item = _build(lines)
            lines = None
            if item is None:
                continue
            items.append(item)
            if len(items) >= MAX_BLOCKS:
                break
            continue
        if lines is not None:
            lines.append(line)
    return items


def parse_feedback(text):
    # The parser runs over agent output: any strange input becomes an empty list, never an exception.
    try:
        return _parse(text)
    except Exception:
        return []


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path=None):
    path = os.path.expanduser(path or DEFAULT_DB)
    directory = os.path.dirname(path) or "."
    if not os.path.isdir(directory):
        os.makedirs(directory, mode=0o700, exist_ok=True)
        os.chmod(directory, 0o700)
    if not os.path.exists(path):
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
        os.chmod(path, 0o600)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    migrate(conn)
    return conn


def migrate(conn):
    # Older databases predate these columns; adding them is additive and keeps every run.
    for table, column, kind in (
        ("runs", "provider", "TEXT"),
        ("harness_feedback", "provider", "TEXT"),
        ("runs", "criteria_met", "TEXT"),
        ("runs", "item", "TEXT"),
        ("runs", "attempt", "INTEGER"),
        ("runs", "escalated", "INTEGER"),
        ("runs", "usage_json", "TEXT"),
    ):
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            with conn:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


def _as_text(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value)
    return json.dumps(value, ensure_ascii=False)


def _as_int(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _as_flag(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return 1 if value else 0
    return 1 if str(value).strip().lower() in ("1", "true", "on", "yes", "sim") else 0


def _run_value(field, value):
    if field in INTEGER_RUN_FIELDS:
        return _as_int(value)
    if field in BOOLEAN_RUN_FIELDS:
        return _as_flag(value)
    text = _as_text(value)
    if text is not None and field in MASKED_RUN_FIELDS:
        text = mask(text)
    return text


def add_run(conn, data, now=None):
    if not isinstance(data, dict):
        raise ValueError("add-run expects a JSON object")
    if "usage" in data and "usage_json" not in data:
        data = {**data, "usage_json": data["usage"]}
    run_id = _as_text(data.get("id")) or uuid.uuid4().hex[:12]
    values = {field: _run_value(field, data.get(field)) for field in RUN_FIELDS}
    columns = ["id", "created_at", *RUN_FIELDS]
    params = [run_id, now or _now(), *(values[field] for field in RUN_FIELDS)]
    with conn:
        conn.execute(
            f"INSERT INTO runs ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
            params,
        )
    return run_id


def add_feedback(conn, run_id, text, now=None, enabled=True):
    if not enabled:
        return 0
    run = conn.execute("SELECT role, provider, model, repo FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise ValueError(f"run not found: {run_id}")
    items = parse_feedback(text)
    created_at = now or _now()
    with conn:
        for item in items:
            conn.execute(
                "INSERT INTO harness_feedback (run_id, created_at, role, provider, model, repo, target, ref, obstacle,"
                " workaround, severity, fingerprint, raw_block) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id, created_at, run["role"], run["provider"], run["model"], run["repo"], item["target"],
                    item["ref"], item["obstacle"], item["workaround"], item["severity"], item["fingerprint"],
                    item["raw_block"],
                ),
            )
    return len(items)


def parse_since(value):
    match = re.fullmatch(r"([0-9]{1,4})([hdw])", value.strip().lower())
    if match is None:
        raise ValueError("--since expects a number followed by h, d, or w, for example 30d")
    unit = {"h": "hours", "d": "days", "w": "weeks"}[match.group(2)]
    return timedelta(**{unit: int(match.group(1))})


def frictions(conn, since="30d", top=20, now=None):
    current = now or datetime.now(timezone.utc)
    cutoff = (current - parse_since(since)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute(
        "SELECT fingerprint, target, ref, severity, run_id, status FROM harness_feedback"
        " WHERE created_at >= ? ORDER BY created_at, id",
        (cutoff,),
    ).fetchall()
    groups = {}
    for row in rows:
        group = groups.get(row["fingerprint"])
        if group is None:
            group = groups[row["fingerprint"]] = {
                "fingerprint": row["fingerprint"],
                "target": row["target"],
                "ref": row["ref"],
                "severity": row["severity"],
                "total": 0,
                "runs": set(),
                "last_run": row["run_id"],
                "status": row["status"],
            }
        group["total"] += 1
        group["runs"].add(row["run_id"])
        group["last_run"] = row["run_id"]
        if SEVERITY_WEIGHT[row["severity"]] > SEVERITY_WEIGHT[group["severity"]]:
            group["severity"] = row["severity"]
        if row["status"] == "open":
            group["status"] = "open"
    ordered = sorted(groups.values(), key=lambda group: (-group["total"], group["fingerprint"]))
    result = []
    for group in ordered[: max(top, 0)]:
        result.append({**group, "runs": len(group["runs"])})
    return result


def mark_fixed(conn, fp, ref):
    if re.fullmatch(r"[0-9a-f]{12}", fp) is None:
        raise ValueError("invalid fingerprint: expected 12 hexadecimal characters")
    fix_ref = truncate(mask(ref), LIMIT_REF)
    with conn:
        cursor = conn.execute(
            "UPDATE harness_feedback SET status = 'fixed', fix_ref = ? WHERE fingerprint = ? AND status = 'open'",
            (fix_ref, fp),
        )
    return cursor.rowcount


def parse_criteria(value):
    """Read a `criteria_met` like '5/6' as (met, total), or None when it is not a valid count."""
    match = re.fullmatch(r"\s*(\d{1,3})\s*/\s*(\d{1,3})\s*", value or "")
    if match is None:
        return None
    met, total = int(match.group(1)), int(match.group(2))
    if total <= 0 or met > total:
        return None
    return met, total


def leverage(conn, since="30d", now=None):
    """Per role and model: runs, first-pass rate, attempts per item, and escalations."""
    current = now or datetime.now(timezone.utc)
    cutoff = (current - parse_since(since)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute(
        "SELECT role, provider, model, item, attempt, criteria_met, escalated FROM runs"
        " WHERE created_at >= ? ORDER BY created_at, id",
        (cutoff,),
    ).fetchall()
    groups = {}
    for row in rows:
        key = (row["role"] or "", row["provider"] or "", row["model"] or "")
        group = groups.get(key)
        if group is None:
            group = groups[key] = {
                "role": row["role"],
                "provider": row["provider"],
                "model": row["model"],
                "runs": 0,
                "first_pass_met": 0,
                "first_pass_total": 0,
                "items": {},
                "escalations": 0,
            }
        group["runs"] += 1
        if row["escalated"]:
            group["escalations"] += 1
        criteria = parse_criteria(row["criteria_met"])
        if row["attempt"] == 1 and criteria is not None:
            group["first_pass_total"] += 1
            if criteria[0] == criteria[1]:
                group["first_pass_met"] += 1
        item = (row["item"] or "").strip()
        if item:
            entry = group["items"].setdefault(item, {"runs": 0, "max_attempt": 0})
            entry["runs"] += 1
            entry["max_attempt"] = max(entry["max_attempt"], row["attempt"] or 0)
    result = []
    for group in groups.values():
        total = group["first_pass_total"]
        attempts = [max(entry["runs"], entry["max_attempt"]) for entry in group["items"].values()]
        result.append(
            {
                **group,
                "items": len(group["items"]),
                "first_pass": group["first_pass_met"] / total if total else None,
                "avg_attempts": sum(attempts) / len(attempts) if attempts else None,
            }
        )
    return sorted(result, key=lambda group: (-group["runs"], group["role"] or "", group["model"] or ""))


def _usage_of(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def savings(conn, since="30d", head_model="claude-opus-5-5", models=None, now=None):
    """Estimated savings: executor tokens at the head price, minus executor and head cost."""
    current = now or datetime.now(timezone.utc)
    cutoff = (current - parse_since(since)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute(
        "SELECT role, usage_json FROM runs WHERE created_at >= ? ORDER BY created_at, id",
        (cutoff,),
    ).fetchall()
    rate_path, document = usage.load_models(models or usage.DEFAULT_MODELS)
    rate = usage.rate_for(document, None, head_model)
    tokens = {key: 0 for key in usage.TOKEN_KEYS}
    executor_runs = 0
    executor_cost = 0.0
    head_runs = 0
    head_cost = 0.0
    counterfactual = 0.0
    unpriced = 0
    for row in rows:
        data = _usage_of(row["usage_json"])
        if data is None:
            continue
        if (row["role"] or "") == "head":
            cost = data.get("head_cost_usd", data.get("cost_usd"))
            if cost is None:
                unpriced += 1
                continue
            head_runs += 1
            head_cost += float(cost)
            continue
        values = data.get("tokens") or {}
        run_tokens = {key: int(values.get(key) or 0) for key in usage.TOKEN_KEYS}
        for key in usage.TOKEN_KEYS:
            tokens[key] += run_tokens[key]
        executor_runs += 1
        cost = data.get("cost_usd")
        if cost is None:
            unpriced += 1
        else:
            executor_cost += float(cost)
        if rate is not None:
            counterfactual += usage.token_cost(run_tokens, rate)
    estimate = None if rate is None else counterfactual - (executor_cost + head_cost)
    return {
        "since": since,
        "head_model": head_model,
        "rate_source": usage.rate_source(rate_path),
        "executor_runs": executor_runs,
        "tokens": tokens,
        "executor_cost": executor_cost,
        "counterfactual": counterfactual if rate is not None else None,
        "head_runs": head_runs,
        "head_cost": head_cost,
        "savings": estimate,
        "unpriced": unpriced,
    }


def list_runs(conn, limit=20):
    return conn.execute(
        "SELECT id, created_at, role, provider, model, status, task, pr_url FROM runs"
        " ORDER BY created_at DESC, id DESC LIMIT ?",
        (max(limit, 0),),
    ).fetchall()


def _read_input(path, stdin):
    if path is None or path == "-":
        return stdin.read()
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def _build_parser():
    parser = argparse.ArgumentParser(prog="report.py", description="Run and harness friction log.")
    parser.add_argument("--db", default=None, help=f"SQLite database path (default: {DEFAULT_DB})")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the database and the tables")

    p_run = sub.add_parser("add-run", help="record a run from JSON")
    p_run.add_argument("--file", default=None, help="JSON file; without it, reads stdin")
    p_run.add_argument("--usage-thread", default=None, help="T3 thread whose executor usage is captured")
    p_run.add_argument("--t3-db", default=None)
    p_run.add_argument("--opencode-db", default=None)
    p_run.add_argument("--models", default=None)

    p_fb = sub.add_parser("add-feedback", help="extract HARNESS_FEEDBACK blocks from a report")
    p_fb.add_argument("--run", required=True, help="id of an already recorded run")
    p_fb.add_argument("--file", default=None, help="report or agent output; without it, reads stdin")
    p_fb.add_argument("--no-harness-feedback", action="store_true", help="ignore the block, without an error")

    p_at = sub.add_parser("frictions", help="group frictions by fingerprint")
    p_at.add_argument("--since", default="30d")
    p_at.add_argument("--top", type=int, default=20)
    p_at.add_argument("--json", action="store_true")

    p_fix = sub.add_parser("mark-fixed", help="mark a fingerprint as fixed")
    p_fix.add_argument("fingerprint")
    p_fix.add_argument("--ref", required=True, help="PR or commit of the fix")

    p_list = sub.add_parser("list-runs", help="list the most recent runs")
    p_list.add_argument("--limit", type=int, default=20)

    p_lev = sub.add_parser("leverage", help="measure first-pass rate and attempts per role and model")
    p_lev.add_argument("--since", default="30d")

    p_sav = sub.add_parser("savings", help="estimate the savings of the round from executor and head usage")
    p_sav.add_argument("--since", default="30d")
    p_sav.add_argument("--head-model", default="claude-opus-5-5")
    p_sav.add_argument("--models", default=None)
    return parser


def main(argv=None, environ=None, stdin=None, stdout=None, stderr=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "add-feedback" and (args.no_harness_feedback or not harness_feedback_enabled(environ)):
            print("harness_feedback off: 0 blocks recorded", file=stdout)
            return 0
        conn = connect(args.db)
        try:
            return _dispatch(conn, args, stdin, stdout, stderr)
        finally:
            conn.close()
    except (sqlite3.Error, OSError, ValueError) as error:
        print(f"error: {error}", file=stderr)
        return 1


def _capture_usage(args, stderr):
    try:
        return usage.executor(
            args.usage_thread, t3_db=args.t3_db, opencode_db=args.opencode_db, models=args.models
        )
    except usage.UsageError as error:
        print(f"usage not captured: {error}", file=stderr)
        return {"t3_thread_id": args.usage_thread, "tokens": None, "cost_usd": None, "cost_source": "not_captured"}


def _dispatch(conn, args, stdin, stdout, stderr):
    if args.command == "init":
        print(conn.execute("PRAGMA database_list").fetchone()["file"], file=stdout)
        return 0
    if args.command == "add-run":
        try:
            data = json.loads(_read_input(args.file, stdin))
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid JSON: {error.msg}") from error
        if args.usage_thread:
            if not isinstance(data, dict):
                raise ValueError("add-run expects a JSON object")
            data["usage"] = _capture_usage(args, stderr)
        print(add_run(conn, data), file=stdout)
        return 0
    if args.command == "add-feedback":
        count = add_feedback(conn, args.run, _read_input(args.file, stdin))
        print(f"{count} blocks recorded", file=stdout)
        return 0
    if args.command == "frictions":
        groups = frictions(conn, args.since, args.top)
        if args.json:
            print(json.dumps(groups, ensure_ascii=False, indent=2), file=stdout)
            return 0
        for group in groups:
            print(
                f"{group['fingerprint']} total={group['total']} runs={group['runs']} {group['severity']}"
                f" {group['target']} {group['status']} ref={group['ref'] or '-'} last_run={group['last_run']}",
                file=stdout,
            )
        return 0
    if args.command == "mark-fixed":
        count = mark_fixed(conn, args.fingerprint, args.ref)
        if count == 0:
            raise ValueError(f"no open friction with fingerprint {args.fingerprint}")
        print(f"{count} frictions marked as fixed", file=stdout)
        return 0
    if args.command == "leverage":
        for group in leverage(conn, args.since):
            pair = (
                f"{group['provider'] or '-'}/{group['model'] or '-'}"
                if (group["provider"] or group["model"])
                else "-"
            )
            first_pass = "n/a" if group["first_pass"] is None else f"{group['first_pass']:.0%}"
            average = "n/a" if group["avg_attempts"] is None else f"{group['avg_attempts']:.2f}"
            print(
                f"{group['role'] or '-'} {pair} runs={group['runs']} first_pass={first_pass}"
                f" avg_attempts={average} escalations={group['escalations']}",
                file=stdout,
            )
        return 0
    if args.command == "savings":
        result = savings(conn, args.since, args.head_model, args.models)
        tokens = result["tokens"]
        print(
            f"since={result['since']} head_model={result['head_model']} rate={result['rate_source']}",
            file=stdout,
        )
        print(
            f"executor: runs={result['executor_runs']} input={tokens['input']} output={tokens['output']}"
            f" reasoning={tokens['reasoning']} cache_read={tokens['cache_read']}"
            f" cache_write={tokens['cache_write']} cost={result['executor_cost']:.4f} usd",
            file=stdout,
        )
        counterfactual = "n/a" if result["counterfactual"] is None else f"{result['counterfactual']:.4f} usd"
        print(f"counterfactual: {counterfactual}", file=stdout)
        print(f"head: runs={result['head_runs']} cost={result['head_cost']:.4f} usd", file=stdout)
        estimate = "n/a" if result["savings"] is None else f"{result['savings']:.4f} usd"
        print(f"savings: {estimate} estimate, not realized savings", file=stdout)
        if result["unpriced"]:
            print(f"unpriced: {result['unpriced']} runs without cost", file=stdout)
        return 0
    for row in list_runs(conn, args.limit):
        task = (row["task"] or "").replace("\n", " ")[:60]
        model = f"{row['provider'] or '-'}/{row['model'] or '-'}" if (row["provider"] or row["model"]) else "-"
        print(
            f"{row['id']} {row['created_at']} {row['role'] or '-'} {model}"
            f" {row['status'] or '-'} {task} {row['pr_url'] or '-'}",
            file=stdout,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())

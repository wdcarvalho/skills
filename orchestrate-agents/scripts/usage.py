#!/usr/bin/env python3
"""Token and cost usage of an executor thread and of a head session. Read-only."""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from urllib.parse import quote

DEFAULT_T3_DB = os.path.join("~", ".t3", "userdata", "statev2.sqlite")
DEFAULT_OPENCODE_DB = os.path.join("~", ".local", "share", "opencode", "opencode.db")
DEFAULT_MODELS = os.path.join("~", ".cache", "opencode", "models.json")
DEFAULT_CLAUDE_PROJECTS = os.path.join("~", ".claude", "projects")

ENV_T3_DB = "ORCHESTRATE_T3_DB"
ENV_OPENCODE_DB = "ORCHESTRATE_OPENCODE_DB"
ENV_MODELS = "ORCHESTRATE_MODELS"
ENV_CLAUDE_PROJECTS = "ORCHESTRATE_CLAUDE_PROJECTS"

PER_MILLION = 1_000_000
LOCK_RETRIES = 3
LOCK_DELAY = 0.2
LOCK_TIMEOUT = 0.5
TOKEN_KEYS = ("input", "output", "reasoning", "cache_read", "cache_write")
SESSION_COLUMNS = (
    "cost", "tokens_input", "tokens_output", "tokens_reasoning", "tokens_cache_read", "tokens_cache_write", "model",
)


class UsageError(Exception):
    """A source is missing, ambiguous, or unreadable."""


def _path(explicit, env_name, default, environ):
    value = explicit or environ.get(env_name) or default
    return os.path.expanduser(value)


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect_readonly(path):
    """Open an existing SQLite file read-only, keeping the WAL visible."""
    target = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(target):
        raise UsageError(f"database not found: {target}")
    try:
        conn = sqlite3.connect(f"file:{quote(target)}?mode=ro", uri=True, timeout=LOCK_TIMEOUT)
    except sqlite3.Error as error:
        raise UsageError(f"cannot open {target}: {error}") from error
    conn.row_factory = sqlite3.Row
    return conn


def _query(conn, sql, params=()):
    # A busy reader retries a few times; never write and never take a lock.
    last = None
    for attempt in range(LOCK_RETRIES):
        try:
            return conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError as error:
            last = error
            if "locked" not in str(error).lower() and "busy" not in str(error).lower():
                raise
            if attempt + 1 < LOCK_RETRIES:
                time.sleep(LOCK_DELAY)
    raise last


def _table(conn, names):
    present = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    for name in names:
        if name in present:
            return name
    raise UsageError(f"none of these tables exist: {', '.join(names)}")


def _as_json(value):
    if not isinstance(value, str) or not value:
        return {}
    try:
        parsed = json.loads(value)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _split_model(raw, provider=None):
    if not raw:
        return provider, None
    if "/" in raw:
        prefix, model = raw.split("/", 1)
        return provider or prefix, model
    return provider, raw


def resolve_thread(t3_db, thread):
    """Map a T3 thread or provider thread to the opencode session behind it."""
    conn = connect_readonly(t3_db)
    try:
        rows = _query(
            conn,
            "SELECT thread_id, provider, provider_thread_id, payload_json FROM orchestration_v2_projection_provider_threads"
            " WHERE thread_id = ? OR provider_thread_id = ? ORDER BY updated_at DESC",
            (thread, thread),
        )
    finally:
        conn.close()
    for row in rows:
        payload = _as_json(row["payload_json"])
        ref = payload.get("nativeThreadRef")
        if not isinstance(ref, dict):
            ref = _as_json(ref)
        native = ref.get("nativeId")
        if not native:
            continue
        selection = (payload.get("nativeMetadata") or {}).get("modelSelection") or {}
        provider, model = _split_model(selection.get("model"), selection.get("provider"))
        return {
            "thread_id": row["thread_id"] or thread,
            "provider": provider or row["provider"],
            "model": model,
            "session": native,
        }
    raise UsageError(f"thread not found: {thread}")


def session_usage(opencode_db, session_id):
    """Tokens and cost of one opencode session, from the newest table only."""
    conn = connect_readonly(opencode_db)
    try:
        table = _table(conn, ("session_v2", "session"))
        rows = _query(conn, f"SELECT {', '.join(SESSION_COLUMNS)} FROM {table} WHERE id = ?", (session_id,))
    finally:
        conn.close()
    if not rows:
        raise UsageError(f"session not found: {session_id}")
    row = rows[0]
    tokens = {
        "input": int(row["tokens_input"] or 0),
        "output": int(row["tokens_output"] or 0),
        "reasoning": int(row["tokens_reasoning"] or 0),
        "cache_read": int(row["tokens_cache_read"] or 0),
        "cache_write": int(row["tokens_cache_write"] or 0),
    }
    selection = _as_json(row["model"])
    return {
        "tokens": tokens,
        "cost": float(row["cost"] or 0.0),
        "provider": selection.get("providerID"),
        "model": selection.get("id"),
    }


def load_models(models):
    path = os.path.expanduser(models)
    if not os.path.isfile(path):
        raise UsageError(f"rate table not found: {path}")
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except ValueError as error:
        raise UsageError(f"invalid rate table: {path}: {error}") from error
    if not isinstance(document, dict):
        raise UsageError(f"invalid rate table: {path}")
    return path, document


def rate_for(document, provider, model):
    """Price per million tokens of a model, searching every provider when the id is ambiguous."""
    if not model:
        return None
    candidates = [provider, model.split("/", 1)[0]] if provider else [model.split("/", 1)[0]]
    candidates.append(None)
    for name in candidates:
        if name is None:
            for entry in document.values():
                rate = ((entry or {}).get("models") or {}).get(model)
                if rate and rate.get("cost"):
                    return rate["cost"]
            continue
        entry = document.get(name) or {}
        rate = (entry.get("models") or {}).get(model)
        if rate and rate.get("cost"):
            return rate["cost"]
    return None


def token_cost(tokens, rate):
    total = 0.0
    for key in TOKEN_KEYS:
        price = rate.get(key)
        if price is None and key == "reasoning":
            price = rate.get("output")
        total += int(tokens.get(key) or 0) * float(price or 0)
    return total / PER_MILLION


def rate_source(path):
    stamp = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc).strftime("%Y-%m-%d")
    return f"models.dev@{stamp}"


def executor(thread, t3_db=None, opencode_db=None, models=None, environ=None):
    """Tokens and cost of the executor behind a T3 thread."""
    environ = os.environ if environ is None else environ
    t3_path = _path(t3_db, ENV_T3_DB, DEFAULT_T3_DB, environ)
    opencode_path = _path(opencode_db, ENV_OPENCODE_DB, DEFAULT_OPENCODE_DB, environ)
    models_path = _path(models, ENV_MODELS, DEFAULT_MODELS, environ)
    link = resolve_thread(t3_path, thread)
    data = session_usage(opencode_path, link["session"])
    provider = data["provider"] or link["provider"]
    model = data["model"] or link["model"]
    rate_path, document = load_models(models_path)
    if data["cost"] > 0:
        cost, source = data["cost"], "opencode"
    else:
        rate = rate_for(document, provider, model)
        cost, source = (None, "missing-rate") if rate is None else (token_cost(data["tokens"], rate), rate_source(rate_path))
    return {
        "t3_thread_id": link["thread_id"],
        "opencode_session_id": link["session"],
        "provider": provider,
        "model": model,
        "tokens": data["tokens"],
        "cost_usd": None if cost is None else round(cost, 9),
        "cost_source": source,
        "captured_at": _now(),
    }


def find_transcript(claude_projects, session):
    if re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z-]{7,63}", session or "") is None:
        raise UsageError(f"invalid session id: {session}")
    root = os.path.expanduser(claude_projects)
    if not os.path.isdir(root):
        raise UsageError(f"claude projects folder not found: {root}")
    direct = os.path.join(root, f"{session}.jsonl")
    if os.path.isfile(direct):
        return direct
    for name in sorted(os.listdir(root)):
        folder = os.path.join(root, name)
        candidate = os.path.join(folder, f"{session}.jsonl")
        if os.path.isdir(folder) and os.path.isfile(candidate):
            return candidate
    raise UsageError(f"transcript not found for session: {session}")


def read_transcript(path):
    """Last cost-state, last model, and deduplicated assistant usage. Never keeps content."""
    state = None
    model = None
    seen = set()
    usage = {key: 0 for key in TOKEN_KEYS}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            if entry.get("type") == "cost-state":
                state = entry
                continue
            if entry.get("type") != "assistant":
                continue
            message = entry.get("message") or {}
            model = message.get("model") or model
            message_id = message.get("id")
            if message_id:
                if message_id in seen:
                    continue
                seen.add(message_id)
            block = message.get("usage") or {}
            usage["input"] += int(block.get("input_tokens") or 0)
            usage["output"] += int(block.get("output_tokens") or 0)
            usage["reasoning"] += int((block.get("output_tokens_details") or {}).get("thinking_tokens") or 0)
            usage["cache_read"] += int(block.get("cache_read_input_tokens") or 0)
            usage["cache_write"] += int(block.get("cache_creation_input_tokens") or 0)
    return state, model, usage


def head(session, claude_projects=None, models=None, environ=None):
    """Cost of a head session, measured from the Claude Code transcript."""
    environ = os.environ if environ is None else environ
    projects = _path(claude_projects, ENV_CLAUDE_PROJECTS, DEFAULT_CLAUDE_PROJECTS, environ)
    models_path = _path(models, ENV_MODELS, DEFAULT_MODELS, environ)
    path = find_transcript(projects, session)
    state, model, usage = read_transcript(path)
    if state is not None and state.get("totalCostUSD") is not None:
        model_usage = state.get("modelUsage") or {}
        if not model and model_usage:
            model = max(model_usage, key=lambda name: (model_usage[name] or {}).get("costUSD") or 0)
        return {
            "head_cost_usd": round(float(state["totalCostUSD"]), 9),
            "head_basis": "transcript",
            "head_model": model,
        }
    _, document = load_models(models_path)
    rate = rate_for(document, None, model)
    # Thinking tokens already count inside output tokens here.
    cost = None if rate is None else token_cost({**usage, "reasoning": 0}, rate)
    return {
        "head_cost_usd": None if cost is None else round(cost, 9),
        "head_basis": "rate-table",
        "head_model": model,
    }


def _build_parser():
    parser = argparse.ArgumentParser(prog="usage.py", description="Token and cost usage, read-only.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exec = sub.add_parser("executor", help="tokens and cost of the executor behind a T3 thread")
    p_exec.add_argument("--thread", required=True, help="T3 thread id or provider thread id")
    p_exec.add_argument("--t3-db", default=None)
    p_exec.add_argument("--opencode-db", default=None)
    p_exec.add_argument("--models", default=None)

    p_head = sub.add_parser("head", help="cost of a head session from the Claude Code transcript")
    p_head.add_argument("--session", required=True)
    p_head.add_argument("--claude-projects", default=None)
    p_head.add_argument("--models", default=None)
    return parser


def main(argv=None, environ=None, stdout=None, stderr=None):
    environ = os.environ if environ is None else environ
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "executor":
            result = executor(
                args.thread, t3_db=args.t3_db, opencode_db=args.opencode_db, models=args.models, environ=environ
            )
        else:
            result = head(
                args.session, claude_projects=args.claude_projects, models=args.models, environ=environ
            )
    except (UsageError, sqlite3.Error, OSError, ValueError) as error:
        print(f"error: {error}", file=stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2), file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())

import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import usage


def make_t3_db(path, thread="thread:test", native_id="ses_test1", provider="opencode",
               model="opencode-go/deepseek-v4.1-flash"):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE orchestration_v2_projection_provider_threads ("
        "provider_thread_id TEXT PRIMARY KEY, thread_id TEXT, provider TEXT, payload_json TEXT,"
        " status TEXT, updated_at TEXT)"
    )
    payload = {
        "nativeThreadRef": {"driver": "opencode", "nativeId": native_id, "strength": "strong"},
        "nativeMetadata": {"modelSelection": {"provider": provider, "model": model}},
    }
    conn.execute(
        "INSERT INTO orchestration_v2_projection_provider_threads VALUES (?, ?, ?, ?, ?, ?)",
        ("provider-thread:1", thread, provider, json.dumps(payload), "idle", "2026-12-02T00:00:00Z"),
    )
    conn.commit()
    conn.close()


def make_opencode_db(path, session_id="ses_test1", table="session_v2", cost=0.0,
                     tokens=(1000000, 1000000, 200000, 2000000, 0), model=None):
    conn = sqlite3.connect(path)
    conn.execute(
        f"CREATE TABLE {table} (id TEXT PRIMARY KEY, parent_id TEXT, cost REAL, tokens_input INTEGER,"
        " tokens_output INTEGER, tokens_reasoning INTEGER, tokens_cache_read INTEGER,"
        " tokens_cache_write INTEGER, model TEXT)"
    )
    model = model or {"id": "deepseek-v4.1-flash", "providerID": "opencode-go"}
    conn.execute(
        f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (session_id, None, cost, *tokens, json.dumps(model)),
    )
    conn.commit()
    conn.close()


def make_models(path, extra=None):
    document = {
        "opencode-go": {
            "models": {
                "deepseek-v4.1-flash": {"cost": {"input": 0.15, "output": 0.6, "cache_read": 0.003}},
            }
        },
        "anthropic": {
            "models": {
                "claude-opus-5-5": {"cost": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5}},
            }
        },
    }
    document.update(extra or {})
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(document, handle)
    return path


def make_transcript(path, session_id, totals=(1.25, 1.75), model="claude-opus-5-5"):
    lines = [
        {
            "type": "assistant",
            "message": {
                "id": "msg-1",
                "model": model,
                "usage": {
                    "input_tokens": 1000,
                    "output_tokens": 500,
                    "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0,
                },
            },
        },
    ]
    for total in totals:
        lines.append(
            {
                "type": "cost-state",
                "sessionId": session_id,
                "totalCostUSD": total,
                "modelUsage": {model: {"inputTokens": 1000, "outputTokens": 500, "costUSD": total}},
            }
        )
    with open(path, "w", encoding="utf-8") as handle:
        for line in lines:
            handle.write(json.dumps(line) + "\n")
    return path


class UsageFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name
        self.t3_db = os.path.join(self.dir, "statev2.sqlite")
        self.opencode_db = os.path.join(self.dir, "opencode.db")
        self.models = make_models(os.path.join(self.dir, "models.json"))

    def executor(self, thread="thread:test", **kwargs):
        return usage.executor(
            thread,
            t3_db=kwargs.pop("t3_db", self.t3_db),
            opencode_db=kwargs.pop("opencode_db", self.opencode_db),
            models=kwargs.pop("models", self.models),
            **kwargs,
        )


class ExecutorResolutionTest(UsageFixture):
    def test_thread_resolves_to_the_opencode_session(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db)
        result = self.executor()
        self.assertEqual(result["t3_thread_id"], "thread:test")
        self.assertEqual(result["opencode_session_id"], "ses_test1")
        self.assertEqual(result["tokens"]["input"], 1000000)

    def test_provider_thread_id_also_resolves(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db)
        result = self.executor(thread="provider-thread:1")
        self.assertEqual(result["opencode_session_id"], "ses_test1")

    def test_session_v1_is_used_when_v2_is_missing(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db, table="session")
        result = self.executor()
        self.assertEqual(result["tokens"]["output"], 1000000)


class ExecutorCostTest(UsageFixture):
    def test_zero_cost_falls_back_to_the_rate_table(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db, cost=0.0)
        result = self.executor()
        self.assertAlmostEqual(result["cost_usd"], 0.876, places=9)
        self.assertTrue(result["cost_source"].startswith("models.dev@"), result["cost_source"])

    def test_positive_cost_uses_the_opencode_value(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db, cost=0.42)
        result = self.executor()
        self.assertAlmostEqual(result["cost_usd"], 0.42, places=9)
        self.assertEqual(result["cost_source"], "opencode")

    def test_missing_rate_keeps_tokens_and_leaves_cost_null(self):
        make_t3_db(self.t3_db)
        make_opencode_db(
            self.opencode_db,
            model={"id": "unknown-model", "providerID": "unknown-provider"},
        )
        result = self.executor()
        self.assertIsNone(result["cost_usd"])
        self.assertEqual(result["cost_source"], "missing-rate")
        self.assertEqual(result["tokens"]["input"], 1000000)

    def test_model_comes_from_the_session_row(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db)
        result = self.executor()
        self.assertEqual(result["provider"], "opencode-go")
        self.assertEqual(result["model"], "deepseek-v4.1-flash")


class HeadCostTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name
        self.projects = os.path.join(self.dir, "projects")
        self.project = os.path.join(self.projects, "-home-example")
        os.makedirs(self.project)
        self.session = "76464699-be96-40f2-9308-3ea4ba6cd55b"
        self.transcript = make_transcript(os.path.join(self.project, f"{self.session}.jsonl"), self.session)
        self.models = make_models(os.path.join(self.dir, "models.json"))

    def head(self, **kwargs):
        return usage.head(
            self.session,
            claude_projects=self.projects,
            models=kwargs.pop("models", self.models),
            **kwargs,
        )

    def test_head_returns_the_last_total_cost_usd(self):
        result = self.head()
        self.assertAlmostEqual(result["head_cost_usd"], 1.75, places=9)
        self.assertEqual(result["head_basis"], "transcript")
        self.assertEqual(result["head_model"], "claude-opus-5-5")

    def test_head_falls_back_to_the_rate_table_without_cost_state(self):
        os.remove(self.transcript)
        make_transcript(os.path.join(self.project, f"{self.session}.jsonl"), self.session, totals=())
        result = self.head()
        self.assertEqual(result["head_basis"], "rate-table")
        self.assertAlmostEqual(result["head_cost_usd"], 0.014, places=9)

    def test_unknown_session_is_a_clear_error(self):
        out, err = io.StringIO(), io.StringIO()
        code = usage.main(
            ["head", "--session", "00000000-0000-0000-0000-000000000000", "--claude-projects", self.projects],
            stdout=out, stderr=err,
        )
        self.assertEqual(code, 1)
        self.assertIn("transcript not found", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


class BrokenSourceTest(UsageFixture):
    def run_cli(self, *argv, environ=None):
        out, err = io.StringIO(), io.StringIO()
        code = usage.main(list(argv), environ=environ or {}, stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def test_missing_database_is_a_clear_error(self):
        code, _, err = self.run_cli(
            "executor", "--thread", "thread:test", "--t3-db", os.path.join(self.dir, "absent.sqlite"),
            "--opencode-db", self.opencode_db, "--models", self.models,
        )
        self.assertEqual(code, 1)
        self.assertIn("not found", err)
        self.assertNotIn("Traceback", err)

    def test_locked_database_is_a_clear_error(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db)
        holder = sqlite3.connect(self.opencode_db)
        self.addCleanup(holder.close)
        holder.execute("BEGIN EXCLUSIVE")
        try:
            code, _, err = self.run_cli(
                "executor", "--thread", "thread:test", "--t3-db", self.t3_db,
                "--opencode-db", self.opencode_db, "--models", self.models,
            )
        finally:
            holder.rollback()
        self.assertEqual(code, 1)
        self.assertIn("locked", err.lower())
        self.assertNotIn("Traceback", err)

    def test_missing_thread_is_a_clear_error(self):
        make_t3_db(self.t3_db)
        code, _, err = self.run_cli(
            "executor", "--thread", "thread:absent", "--t3-db", self.t3_db,
            "--opencode-db", self.opencode_db, "--models", self.models,
        )
        self.assertEqual(code, 1)
        self.assertIn("thread not found", err)

    def test_paths_come_from_the_environment(self):
        make_t3_db(self.t3_db)
        make_opencode_db(self.opencode_db)
        code, out, err = self.run_cli(
            "executor", "--thread", "thread:test",
            environ={
                usage.ENV_T3_DB: self.t3_db,
                usage.ENV_OPENCODE_DB: self.opencode_db,
                usage.ENV_MODELS: self.models,
            },
        )
        self.assertEqual(code, 0, err)
        self.assertIn("ses_test1", out)


if __name__ == "__main__":
    unittest.main()

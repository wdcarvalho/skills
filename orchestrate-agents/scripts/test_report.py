import io
import json
import os
import sqlite3
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import report


def block(target="template", obstacle="brief without the context path", severity="cheap-workaround", ref=None, workaround=None):
    lines = ["HARNESS_FEEDBACK", f"target: {target}"]
    if ref is not None:
        lines.append(f"ref: {ref}")
    lines.append(f"obstacle: {obstacle}")
    if workaround is not None:
        lines.append(f"workaround: {workaround}")
    lines.append(f"severity: {severity}")
    lines.append("END_HARNESS_FEEDBACK")
    return "\n".join(lines)


class ParserTest(unittest.TestCase):
    def test_valid_block(self):
        items = report.parse_feedback("text before\n" + block(ref="templates/context.md", workaround="read the brief") + "\nPR: x")
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["target"], "template")
        self.assertEqual(item["ref"], "templates/context.md")
        self.assertEqual(item["obstacle"], "brief without the context path")
        self.assertEqual(item["workaround"], "read the brief")
        self.assertEqual(item["severity"], "cheap-workaround")
        self.assertEqual(len(item["fingerprint"]), 12)

    def test_optional_fields_can_be_empty(self):
        item = report.parse_feedback(block(severity="blocked"))[0]
        self.assertEqual(item["ref"], "")
        self.assertEqual(item["workaround"], "")

    def test_invalid_blocks_are_discarded_whole(self):
        invalid = [
            block(target="role-guide"),
            block(severity="severe"),
            block(obstacle=""),
            "HARNESS_FEEDBACK\ntarget: skill\nseverity: blocked\nEND_HARNESS_FEEDBACK",
            "HARNESS_FEEDBACK\ntarget: skill\nobstacle: no closing mark\nseverity: blocked",
            "END_HARNESS_FEEDBACK",
        ]
        for text in invalid:
            with self.subTest(text=text):
                self.assertEqual(report.parse_feedback(text), [])

    def test_invalid_block_does_not_discard_valid_neighbours(self):
        text = block(target="missing") + "\n" + block(obstacle="second valid block")
        items = report.parse_feedback(text)
        self.assertEqual([item["obstacle"] for item in items], ["second valid block"])

    def test_fourth_block_is_ignored(self):
        text = "\n".join(block(obstacle=f"distinct obstacle {word}") for word in ("alpha", "beta", "gamma", "delta"))
        items = report.parse_feedback(text)
        self.assertEqual(len(items), 3)
        self.assertNotIn("delta", " ".join(item["obstacle"] for item in items))

    def test_repeated_key_keeps_first(self):
        text = "HARNESS_FEEDBACK\ntarget: skill\ntarget: sandbox\nobstacle: first\nobstacle: second\nseverity: blocked\nEND_HARNESS_FEEDBACK"
        item = report.parse_feedback(text)[0]
        self.assertEqual(item["target"], "skill")
        self.assertEqual(item["obstacle"], "first")

    def test_unknown_key_is_ignored(self):
        text = "HARNESS_FEEDBACK\nfingerprint: abc\ntarget: skill\nobstacle: x\nextra: y\nseverity: blocked\nEND_HARNESS_FEEDBACK"
        item = report.parse_feedback(text)[0]
        self.assertNotEqual(item["fingerprint"], "abc")
        self.assertNotIn("extra", item["raw_block"])

    def test_agent_fingerprint_never_wins(self):
        with_agent = "HARNESS_FEEDBACK\nfingerprint: 000000000000\ntarget: skill\nobstacle: x\nseverity: blocked\nEND_HARNESS_FEEDBACK"
        without = "HARNESS_FEEDBACK\ntarget: skill\nobstacle: x\nseverity: blocked\nEND_HARNESS_FEEDBACK"
        self.assertEqual(report.parse_feedback(with_agent)[0]["fingerprint"], report.parse_feedback(without)[0]["fingerprint"])

    def test_markers_ignore_case_and_spacing(self):
        text = "  harness_feedback  \nTARGET: Skill\n obstacle : something got stuck \nSeverity: BLOCKED\n  end_harness_feedback "
        items = report.parse_feedback(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["target"], "skill")
        self.assertEqual(items[0]["severity"], "blocked")

    def test_markdown_decorated_markers(self):
        text = "**HARNESS_FEEDBACK**\ntarget: config\nobstacle: x\nseverity: blocked\n`END_HARNESS_FEEDBACK`"
        self.assertEqual(len(report.parse_feedback(text)), 1)

    def test_never_raises(self):
        for value in (None, 123, b"bytes", ["list"], "\x00\x01HARNESS_FEEDBACK\n\xff", ""):
            with self.subTest(value=value):
                self.assertEqual(report.parse_feedback(value), [])


class FingerprintTest(unittest.TestCase):
    def test_numeric_variants_share_group(self):
        fingerprints = {
            report.fingerprint("tool", "t3", f"timeout of {value} at launch")
            for value in ("30s", "300s", "45 s")
        }
        self.assertEqual(len(fingerprints), 1)

    def test_accents_and_case_are_ignored(self):
        self.assertEqual(
            report.fingerprint("skill", "SKILL.md", "Naïve AMBIGUOUS"),
            report.fingerprint("skill", "skill.md", "naive ambiguous"),
        )

    def test_different_target_or_text_changes_fingerprint(self):
        base = report.fingerprint("skill", "", "ambiguous brief")
        self.assertNotEqual(base, report.fingerprint("template", "", "ambiguous brief"))
        self.assertNotEqual(base, report.fingerprint("skill", "", "broken brief"))

    def test_normalize(self):
        self.assertEqual(report.normalize("  Failure 30 s in Action!! "), "failure#s in action")

    def test_parser_groups_numeric_variants(self):
        fingerprints = {
            report.parse_feedback(block(obstacle=f"CLI took {value} to answer"))[0]["fingerprint"]
            for value in ("30s", "300s", "45 s")
        }
        self.assertEqual(len(fingerprints), 1)


class MaskingTest(unittest.TestCase):
    def test_email_is_masked(self):
        item = report.parse_feedback(block(obstacle="sent to person.test@example.com and it failed"))[0]
        self.assertNotIn("@", item["obstacle"])
        self.assertIn("[email omitted]", item["obstacle"])
        self.assertNotIn("@", item["raw_block"])

    def test_cpf_is_masked(self):
        item = report.parse_feedback(block(workaround="used 123.456.789-09 in the test"))[0]
        self.assertNotIn("123.456.789-09", item["workaround"])
        self.assertIn("[CPF omitted]", item["workaround"])

    def test_phone_and_token_are_masked(self):
        text = "call (11) 91234-5678 with ghp_" + "a" * 24
        item = report.parse_feedback(block(obstacle=text))[0]
        self.assertIn("[phone omitted]", item["obstacle"])
        self.assertIn("[secret omitted]", item["obstacle"])
        self.assertNotIn("ghp_", item["obstacle"])

    def test_ref_is_masked(self):
        item = report.parse_feedback(block(ref="person.test@example.com"))[0]
        self.assertNotIn("@", item["ref"])

    def test_masking_happens_before_truncation(self):
        obstacle = "x" * 290 + " person.test@example.com"
        item = report.parse_feedback(block(obstacle=obstacle))[0]
        self.assertNotIn("person", item["obstacle"])
        self.assertNotIn("@", item["obstacle"])

    def test_uuid_and_full_sha_are_kept(self):
        identifier = "2e98a37" + "0" * 33
        uuid_value = "123e4567-e89b-12d3-a456-426614174000"
        item = report.parse_feedback(block(obstacle=f"commit {identifier} and run {uuid_value}"))[0]
        self.assertIn(identifier, item["obstacle"])
        self.assertIn(uuid_value, item["obstacle"])


class TruncationTest(unittest.TestCase):
    def test_limits(self):
        item = report.parse_feedback(block(obstacle="o" * 500, workaround="w" * 500, ref="r" * 500))[0]
        self.assertEqual(len(item["obstacle"]), report.LIMIT_TEXT)
        self.assertEqual(len(item["workaround"]), report.LIMIT_TEXT)
        self.assertEqual(len(item["ref"]), report.LIMIT_REF)

    def test_text_within_limit_is_untouched(self):
        item = report.parse_feedback(block(obstacle="o" * 300))[0]
        self.assertEqual(len(item["obstacle"]), 300)

    def test_cut_never_leaves_half_a_marker(self):
        prefix = "x" * (report.LIMIT_TEXT - 5)
        item = report.parse_feedback(block(obstacle=prefix + "a@b.co end"))[0]
        self.assertNotIn("[e-m", item["obstacle"].replace("[email omitted]", ""))


class FlagTest(unittest.TestCase):
    def test_default_is_on(self):
        self.assertTrue(report.harness_feedback_enabled({}))

    def test_off_values(self):
        for value in ("0", "false", "OFF", "no"):
            with self.subTest(value=value):
                self.assertFalse(report.harness_feedback_enabled({report.ENV_FLAG: value}))

    def test_on_values(self):
        for value in ("1", "true", "on", ""):
            with self.subTest(value=value):
                self.assertTrue(report.harness_feedback_enabled({report.ENV_FLAG: value}))

    def test_legacy_variable_is_still_read(self):
        self.assertFalse(report.harness_feedback_enabled({report.LEGACY_ENV_FLAG: "0"}))
        self.assertTrue(
            report.harness_feedback_enabled({report.ENV_FLAG: "1", report.LEGACY_ENV_FLAG: "0"})
        )


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "data", "runs.sqlite")

    def run_cli(self, *argv, stdin="", environ=None):
        out, err = io.StringIO(), io.StringIO()
        code = report.main(["--db", self.path, *argv], environ=environ, stdin=io.StringIO(stdin), stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def new_run(self, **extra):
        data = {
            "id": "run-1", "role": "implementation", "provider": "anthropic", "model": "claude-sonnet",
            "repo": "example/repo", "status": "done",
        }
        data.update(extra)
        code, out, _ = self.run_cli("add-run", stdin=json.dumps(data))
        self.assertEqual(code, 0)
        return out.strip()

    def count(self, table="harness_feedback"):
        conn = report.connect(self.path)
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            conn.close()

    def test_init_creates_private_files(self):
        code, _, _ = self.run_cli("init")
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.path)).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)

    def test_schema_and_indexes(self):
        conn = report.connect(self.path)
        try:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
            columns = [row[1] for row in conn.execute("PRAGMA table_info(harness_feedback)")]
        finally:
            conn.close()
        self.assertLessEqual({"runs", "harness_feedback"}, tables)
        self.assertLessEqual(
            {"idx_harness_feedback_fingerprint", "idx_harness_feedback_created_at", "idx_harness_feedback_status"}, indexes
        )
        self.assertEqual(
            columns,
            ["id", "run_id", "created_at", "role", "provider", "model", "repo", "target", "ref", "obstacle",
             "workaround", "severity", "fingerprint", "raw_block", "status", "fix_ref"],
        )

    def test_add_feedback_stores_blocks_with_run_context(self):
        run_id = self.new_run()
        code, out, _ = self.run_cli("add-feedback", "--run", run_id, stdin=block(ref="SKILL.md"))
        self.assertEqual(code, 0)
        self.assertIn("1 blocks", out)
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT * FROM harness_feedback").fetchone()
        finally:
            conn.close()
        self.assertEqual(
            (row["role"], row["provider"], row["model"], row["repo"], row["status"]),
            ("implementation", "anthropic", "claude-sonnet", "example/repo", "open"),
        )

    def test_add_feedback_from_file(self):
        run_id = self.new_run()
        report_file = os.path.join(self.tmp.name, "report.md")
        with open(report_file, "w", encoding="utf-8") as handle:
            handle.write(block())
        code, _, _ = self.run_cli("add-feedback", "--run", run_id, "--file", report_file)
        self.assertEqual(code, 0)
        self.assertEqual(self.count(), 1)

    def test_flag_off_by_option_is_silent(self):
        run_id = self.new_run()
        code, out, err = self.run_cli("add-feedback", "--run", run_id, "--no-harness-feedback", stdin=block())
        self.assertEqual((code, err), (0, ""))
        self.assertIn("off", out)
        self.assertEqual(self.count(), 0)

    def test_flag_off_by_env_is_silent_even_with_unknown_run(self):
        code, _, err = self.run_cli("add-feedback", "--run", "missing", stdin=block(), environ={report.ENV_FLAG: "0"})
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.count(), 0)

    def test_flag_on_by_env_registers(self):
        run_id = self.new_run()
        code, _, _ = self.run_cli("add-feedback", "--run", run_id, stdin=block(), environ={report.ENV_FLAG: "1"})
        self.assertEqual(code, 0)
        self.assertEqual(self.count(), 1)

    def test_unknown_run_is_an_error_when_enabled(self):
        code, _, err = self.run_cli("add-feedback", "--run", "missing", stdin=block())
        self.assertEqual(code, 1)
        self.assertIn("run not found", err)

    def test_report_without_block_registers_zero(self):
        run_id = self.new_run()
        code, out, _ = self.run_cli("add-feedback", "--run", run_id, stdin="state: done\nno friction")
        self.assertEqual(code, 0)
        self.assertIn("0 blocks", out)

    def test_add_run_masks_free_text(self):
        self.new_run(summary="spoke with person.test@example.com", task="CPF 123.456.789-09")
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT summary, task FROM runs").fetchone()
        finally:
            conn.close()
        self.assertNotIn("@", row["summary"])
        self.assertNotIn("123.456.789-09", row["task"])

    def test_add_run_rejects_invalid_json(self):
        code, _, err = self.run_cli("add-run", stdin="{not json")
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON", err)

    def test_add_run_stores_criteria_met(self):
        self.new_run(id="run-gate", criteria_met="5/6")
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT criteria_met FROM runs WHERE id = 'run-gate'").fetchone()
        finally:
            conn.close()
        self.assertEqual(row["criteria_met"], "5/6")

    def test_criteria_met_is_optional(self):
        self.new_run(id="run-no-gate")
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT criteria_met FROM runs WHERE id = 'run-no-gate'").fetchone()
        finally:
            conn.close()
        self.assertIsNone(row["criteria_met"])

    def test_old_database_gains_criteria_met_and_keeps_runs(self):
        old_schema = (
            "CREATE TABLE runs (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, parent_run TEXT, role TEXT,"
            " model TEXT, task TEXT, repo TEXT, branch TEXT, base TEXT, commit_sha TEXT, pr_url TEXT, status TEXT,"
            " summary TEXT, assumptions TEXT, workarounds TEXT, verification TEXT, pending TEXT, raw_report TEXT)"
        )
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute(old_schema)
        conn.execute("INSERT INTO runs (id, created_at, status) VALUES ('old-2', '2020-01-01T00:00:00Z', 'done')")
        conn.commit()
        conn.close()
        conn = report.connect(self.path)
        try:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
            row = conn.execute("SELECT status, criteria_met FROM runs WHERE id = 'old-2'").fetchone()
        finally:
            conn.close()
        self.assertIn("criteria_met", columns)
        self.assertEqual((row["status"], row["criteria_met"]), ("done", None))

    def test_frictions_group_by_fingerprint_and_order_by_total(self):
        for index in range(3):
            run_id = self.new_run(id=f"run-{index}")
            self.run_cli("add-feedback", "--run", run_id, stdin=block(obstacle=f"CLI took {30 * (index + 1)}s", severity="costly-workaround"))
        other = self.new_run(id="run-x")
        self.run_cli("add-feedback", "--run", other, stdin=block(target="sandbox", obstacle="no network", severity="blocked"))
        code, out, _ = self.run_cli("frictions", "--since", "30d", "--top", "20", "--json")
        self.assertEqual(code, 0)
        groups = json.loads(out)
        self.assertEqual([group["total"] for group in groups], [3, 1])
        self.assertEqual(groups[0]["runs"], 3)
        self.assertEqual(groups[0]["target"], "template")
        self.assertEqual(groups[1]["severity"], "blocked")

    def test_frictions_top_and_since(self):
        conn = report.connect(self.path)
        try:
            report.add_run(conn, {"id": "r1", "role": "p"}, now="2020-01-01T00:00:00Z")
            report.add_feedback(conn, "r1", block(obstacle="old"), now="2020-01-01T00:00:00Z")
            report.add_run(conn, {"id": "r2", "role": "p"})
            report.add_feedback(conn, "r2", block(obstacle="new one") + "\n" + block(obstacle="new two"))
            self.assertEqual(len(report.frictions(conn, "30d", 20)), 2)
            self.assertEqual(len(report.frictions(conn, "30d", 1)), 1)
            self.assertEqual(len(report.frictions(conn, "9999d", 20)), 3)
            self.assertEqual(len(report.frictions(conn, "1d", 20)), 2)
        finally:
            conn.close()

    def test_frictions_text_output(self):
        run_id = self.new_run()
        self.run_cli("add-feedback", "--run", run_id, stdin=block(ref="SKILL.md"))
        code, out, _ = self.run_cli("frictions")
        self.assertEqual(code, 0)
        self.assertIn("total=1", out)
        self.assertIn("ref=SKILL.md", out)

    def test_invalid_since(self):
        code, _, err = self.run_cli("frictions", "--since", "yesterday")
        self.assertEqual(code, 1)
        self.assertIn("--since", err)

    def test_mark_fixed(self):
        run_id = self.new_run()
        self.run_cli("add-feedback", "--run", run_id, stdin=block())
        fingerprint = json.loads(self.run_cli("frictions", "--json")[1])[0]["fingerprint"]
        code, out, _ = self.run_cli("mark-fixed", fingerprint, "--ref", "PR #3")
        self.assertEqual(code, 0)
        self.assertIn("1 frictions", out)
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT status, fix_ref FROM harness_feedback").fetchone()
        finally:
            conn.close()
        self.assertEqual((row["status"], row["fix_ref"]), ("fixed", "PR #3"))
        self.assertEqual(self.run_cli("mark-fixed", fingerprint, "--ref", "PR #3")[0], 1)

    def test_mark_fixed_rejects_bad_fingerprint(self):
        code, _, err = self.run_cli("mark-fixed", "xyz", "--ref", "PR #3")
        self.assertEqual(code, 1)
        self.assertIn("invalid fingerprint", err)

    def test_list_runs(self):
        self.new_run(id="run-a", task="first task")
        code, out, _ = self.run_cli("list-runs")
        self.assertEqual(code, 0)
        self.assertIn("run-a", out)
        self.assertIn("first task", out)

    def test_list_runs_shows_provider_and_model(self):
        self.new_run(id="run-b", provider="opencode", model="deepseek-v4.1-flash")
        code, out, _ = self.run_cli("list-runs")
        self.assertEqual(code, 0)
        self.assertIn("opencode/deepseek-v4.1-flash", out)

    def test_provider_is_optional(self):
        code, out, _ = self.run_cli("add-run", stdin=json.dumps({"id": "legacy-run", "role": "implementation"}))
        self.assertEqual(code, 0)
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT provider, model FROM runs WHERE id = 'legacy-run'").fetchone()
        finally:
            conn.close()
        self.assertEqual((row["provider"], row["model"]), (None, None))

    def test_old_database_gains_provider_and_keeps_runs(self):
        old_schema = (
            "CREATE TABLE runs (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, parent_run TEXT, role TEXT,"
            " model TEXT, task TEXT, repo TEXT, branch TEXT, base TEXT, commit_sha TEXT, pr_url TEXT, status TEXT,"
            " summary TEXT, assumptions TEXT, workarounds TEXT, verification TEXT, pending TEXT, raw_report TEXT)"
        )
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute(old_schema)
        conn.execute("INSERT INTO runs (id, created_at, model) VALUES ('old-1', '2020-01-01T00:00:00Z', 'old-model')")
        conn.commit()
        conn.close()
        conn = report.connect(self.path)
        try:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
            row = conn.execute("SELECT model, provider FROM runs WHERE id = 'old-1'").fetchone()
            feedback_columns = {row["name"] for row in conn.execute("PRAGMA table_info(harness_feedback)")}
        finally:
            conn.close()
        self.assertIn("provider", columns)
        self.assertIn("provider", feedback_columns)
        self.assertEqual((row["model"], row["provider"]), ("old-model", None))

    def test_feedback_never_changes_run_result(self):
        run_id = self.new_run(status="done")
        self.run_cli("add-feedback", "--run", run_id, stdin=block(severity="blocked"))
        conn = report.connect(self.path)
        try:
            status = conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(status, "done")


class LeverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "data", "runs.sqlite")

    def run_cli(self, *argv, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        code = report.main(
            ["--db", self.path, *argv], environ={}, stdin=io.StringIO(stdin), stdout=out, stderr=err
        )
        return code, out.getvalue(), err.getvalue()

    def new_run(self, **extra):
        data = {
            "id": "run-1", "role": "implementation", "provider": "anthropic", "model": "claude-sonnet",
            "repo": "example/repo", "status": "done",
        }
        data.update(extra)
        code, _, err = self.run_cli("add-run", stdin=json.dumps(data))
        self.assertEqual(code, 0, err)

    def test_leverage_first_pass_rate_and_attempts(self):
        for data in (
            {"id": "r1", "item": "hook", "attempt": 1, "criteria_met": "6/6"},
            {"id": "r2", "item": "leverage", "attempt": 1, "criteria_met": "5/6"},
            {"id": "r3", "item": "leverage", "attempt": 2, "criteria_met": "6/6"},
        ):
            self.new_run(**data)
        code, out, err = self.run_cli("leverage")
        self.assertEqual(code, 0, err)
        self.assertIn("implementation anthropic/claude-sonnet", out)
        self.assertIn("runs=3", out)
        self.assertIn("first_pass=50%", out)
        self.assertIn("avg_attempts=1.50", out)
        self.assertIn("escalations=0", out)

    def test_leverage_counts_escalations(self):
        self.new_run(id="a", item="hook", attempt=1, criteria_met="1/1")
        self.new_run(id="b", item="hook", attempt=2, criteria_met="1/1", escalated=True)
        code, out, _ = self.run_cli("leverage")
        self.assertEqual(code, 0)
        self.assertIn("escalations=1", out)

    def test_leverage_keeps_pairs_apart(self):
        self.new_run(id="a")
        self.new_run(id="b", role="closer", provider="opencode", model="deepseek-v4.1-flash")
        code, out, _ = self.run_cli("leverage")
        self.assertEqual(code, 0)
        self.assertEqual(len([line for line in out.splitlines() if line.strip()]), 2)
        self.assertIn("closer opencode/deepseek-v4.1-flash", out)

    def test_leverage_reports_no_first_pass_without_attempts(self):
        self.new_run(id="a")
        code, out, _ = self.run_cli("leverage")
        self.assertEqual(code, 0)
        self.assertIn("first_pass=n/a", out)
        self.assertIn("avg_attempts=n/a", out)

    def test_leverage_since_filters_runs(self):
        conn = report.connect(self.path)
        try:
            report.add_run(conn, {"id": "old", "role": "p", "model": "m"}, now="2020-01-01T00:00:00Z")
            report.add_run(conn, {"id": "new", "role": "p", "model": "m"})
        finally:
            conn.close()
        self.assertIn("runs=1", self.run_cli("leverage")[1])
        self.assertIn("runs=2", self.run_cli("leverage", "--since", "9999d")[1])

    def test_leverage_rejects_invalid_since(self):
        code, _, err = self.run_cli("leverage", "--since", "yesterday")
        self.assertEqual(code, 1)
        self.assertIn("--since", err)

    def test_run_stores_item_attempt_and_escalated(self):
        self.new_run(id="fields", item="leverage", attempt=2, escalated=True)
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT item, attempt, escalated FROM runs WHERE id = 'fields'").fetchone()
        finally:
            conn.close()
        self.assertEqual((row["item"], row["attempt"], row["escalated"]), ("leverage", 2, 1))

    def test_new_fields_are_optional(self):
        self.new_run(id="plain")
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT item, attempt, escalated FROM runs WHERE id = 'plain'").fetchone()
        finally:
            conn.close()
        self.assertEqual((row["item"], row["attempt"], row["escalated"]), (None, None, None))

    def test_invalid_attempt_and_item_are_safe(self):
        self.new_run(id="odd", item="person.test@example.com", attempt="two")
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT item, attempt FROM runs WHERE id = 'odd'").fetchone()
        finally:
            conn.close()
        self.assertIsNone(row["attempt"])
        self.assertNotIn("@", row["item"])

    def test_leverage_opens_old_database_without_the_new_columns(self):
        old_schema = (
            "CREATE TABLE runs (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, parent_run TEXT, role TEXT,"
            " model TEXT, task TEXT, repo TEXT, branch TEXT, base TEXT, commit_sha TEXT, pr_url TEXT, status TEXT,"
            " summary TEXT, assumptions TEXT, workarounds TEXT, verification TEXT, pending TEXT, raw_report TEXT)"
        )
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute(old_schema)
        conn.execute(
            "INSERT INTO runs (id, created_at, role, model, status) VALUES (?, ?, ?, ?, ?)",
            ("old-3", report._now(), "closer", "old-model", "done"),
        )
        conn.commit()
        conn.close()
        code, out, err = self.run_cli("leverage")
        self.assertEqual(code, 0, err)
        self.assertIn("closer -/old-model", out)
        self.assertIn("runs=1", out)
        self.assertIn("first_pass=n/a", out)
        self.assertIn("avg_attempts=n/a", out)
        self.assertIn("escalations=0", out)


def build_t3_db(path, thread="thread:usage", native_id="ses_usage1"):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE orchestration_v2_projection_provider_threads ("
        "provider_thread_id TEXT PRIMARY KEY, thread_id TEXT, provider TEXT, payload_json TEXT,"
        " status TEXT, updated_at TEXT)"
    )
    payload = {
        "nativeThreadRef": {"driver": "opencode", "nativeId": native_id, "strength": "strong"},
        "nativeMetadata": {"modelSelection": {"provider": "opencode-go", "model": "opencode-go/deepseek-v4.1-flash"}},
    }
    conn.execute(
        "INSERT INTO orchestration_v2_projection_provider_threads VALUES (?, ?, ?, ?, ?, ?)",
        ("provider-thread:usage", thread, "opencode", json.dumps(payload), "idle", "2026-12-02T00:00:00Z"),
    )
    conn.commit()
    conn.close()


def build_opencode_db(path, session_id="ses_usage1", cost=0.0,
                      tokens=(1000000, 1000000, 0, 0, 0)):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, cost REAL, tokens_input INTEGER,"
        " tokens_output INTEGER, tokens_reasoning INTEGER, tokens_cache_read INTEGER,"
        " tokens_cache_write INTEGER, model TEXT)"
    )
    conn.execute(
        "INSERT INTO session_v2 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (session_id, None, cost, *tokens, json.dumps({"id": "deepseek-v4.1-flash", "providerID": "opencode-go"})),
    )
    conn.commit()
    conn.close()


def build_models(path):
    document = {
        "opencode-go": {
            "models": {"deepseek-v4.1-flash": {"cost": {"input": 0.15, "output": 0.6, "cache_read": 0.003}}}
        },
        "anthropic": {
            "models": {"claude-opus-5-5": {"cost": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5}}}
        },
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(document, handle)
    return path


class UsageRecordTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "data", "runs.sqlite")
        self.t3_db = os.path.join(self.tmp.name, "statev2.sqlite")
        self.opencode_db = os.path.join(self.tmp.name, "opencode.db")
        self.models = build_models(os.path.join(self.tmp.name, "models.json"))
        build_t3_db(self.t3_db)
        build_opencode_db(self.opencode_db, cost=0.0)

    def run_cli(self, *argv, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        code = report.main(
            ["--db", self.path, *argv], environ={}, stdin=io.StringIO(stdin), stdout=out, stderr=err
        )
        return code, out.getvalue(), err.getvalue()

    def usage_argv(self):
        return ("--t3-db", self.t3_db, "--opencode-db", self.opencode_db, "--models", self.models)

    def stored_usage(self, run_id):
        conn = report.connect(self.path)
        try:
            row = conn.execute("SELECT usage_json FROM runs WHERE id = ?", (run_id,)).fetchone()
        finally:
            conn.close()
        return json.loads(row["usage_json"]) if row and row["usage_json"] else None

    def test_usage_object_is_stored_in_its_column(self):
        payload = {"t3_thread_id": "thread:x", "tokens": {"input": 10}, "cost_usd": 0.1, "cost_source": "opencode"}
        code, _, err = self.run_cli(
            "add-run", stdin=json.dumps({"id": "run-usage", "role": "implementation", "usage": payload})
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(self.stored_usage("run-usage")["tokens"]["input"], 10)

    def test_add_run_usage_thread_merges_the_executor_usage(self):
        code, _, err = self.run_cli(
            "add-run", "--usage-thread", "thread:usage", *self.usage_argv(),
            stdin=json.dumps({"id": "run-thread", "role": "implementation", "provider": "opencode"}),
        )
        self.assertEqual(code, 0, err)
        usage = self.stored_usage("run-thread")
        self.assertEqual(usage["opencode_session_id"], "ses_usage1")
        self.assertEqual(usage["tokens"]["input"], 1000000)
        self.assertEqual(usage["cost_source"][:10], "models.dev")

    def test_unknown_thread_is_recorded_as_not_captured(self):
        code, _, err = self.run_cli(
            "add-run", "--usage-thread", "thread:absent", *self.usage_argv(),
            stdin=json.dumps({"id": "run-missing", "role": "implementation"}),
        )
        self.assertEqual(code, 0, err)
        usage = self.stored_usage("run-missing")
        self.assertEqual(usage["cost_source"], "not_captured")
        self.assertIsNone(usage["cost_usd"])

    def test_old_database_gains_usage_json_and_keeps_runs(self):
        old_schema = (
            "CREATE TABLE runs (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, parent_run TEXT, role TEXT,"
            " model TEXT, task TEXT, repo TEXT, branch TEXT, base TEXT, commit_sha TEXT, pr_url TEXT, status TEXT,"
            " summary TEXT, assumptions TEXT, workarounds TEXT, verification TEXT, pending TEXT, raw_report TEXT)"
        )
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute(old_schema)
        conn.execute("INSERT INTO runs (id, created_at, status) VALUES ('old-usage', '2020-01-01T00:00:00Z', 'done')")
        conn.commit()
        conn.close()
        conn = report.connect(self.path)
        try:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
            row = conn.execute("SELECT status, usage_json FROM runs WHERE id = 'old-usage'").fetchone()
        finally:
            conn.close()
        self.assertIn("usage_json", columns)
        self.assertEqual((row["status"], row["usage_json"]), ("done", None))


class SavingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "data", "runs.sqlite")
        self.models = build_models(os.path.join(self.tmp.name, "models.json"))

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = report.main(
            ["--db", self.path, *argv], environ={}, stdin=io.StringIO(""), stdout=out, stderr=err
        )
        return code, out.getvalue(), err.getvalue()

    def add(self, conn, run_id, role, usage, now=None):
        report.add_run(conn, {"id": run_id, "role": role, "provider": "opencode", "usage": usage}, now=now)

    def seed(self):
        conn = report.connect(self.path)
        try:
            self.add(
                conn, "exec-1", "implementation",
                {"tokens": {"input": 1000000, "output": 1000000, "reasoning": 0, "cache_read": 0, "cache_write": 0},
                 "cost_usd": 0.1, "cost_source": "opencode"},
            )
            self.add(
                conn, "exec-2", "implementation",
                {"tokens": {"input": 1000000, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
                 "cost_usd": 0.05, "cost_source": "models.dev@2026-10-13"},
            )
            self.add(
                conn, "head-1", "head",
                {"head_cost_usd": 0.5, "head_basis": "transcript", "head_model": "claude-opus-5-5"},
            )
        finally:
            conn.close()

    def test_savings_separates_executor_counterfactual_and_head(self):
        self.seed()
        code, out, err = self.run_cli("savings", "--models", self.models)
        self.assertEqual(code, 0, err)
        self.assertIn("executor:", out)
        self.assertIn("cost=0.1500 usd", out)
        self.assertIn("counterfactual: 28.0000 usd", out)
        self.assertIn("head: runs=1 cost=0.5000 usd", out)
        self.assertIn("savings: 27.3500 usd estimate, not realized savings", out)

    def test_savings_counts_head_runs_apart(self):
        self.seed()
        _, out, _ = self.run_cli("savings", "--models", self.models)
        executor = next(line for line in out.splitlines() if line.startswith("executor:"))
        self.assertIn("runs=2", executor)

    def test_savings_since_filters_runs(self):
        conn = report.connect(self.path)
        try:
            self.add(conn, "old", "implementation", {"tokens": {"input": 1000000}, "cost_usd": 0.1},
                     now="2020-01-01T00:00:00Z")
            self.add(conn, "new", "implementation", {"tokens": {"input": 1000000}, "cost_usd": 0.1})
        finally:
            conn.close()
        self.assertIn("runs=1", self.run_cli("savings", "--since", "30d", "--models", self.models)[1])
        self.assertIn("runs=2", self.run_cli("savings", "--since", "9999d", "--models", self.models)[1])

    def test_savings_without_usage_is_zero(self):
        conn = report.connect(self.path)
        try:
            report.add_run(conn, {"id": "plain", "role": "implementation"})
        finally:
            conn.close()
        code, out, err = self.run_cli("savings", "--models", self.models)
        self.assertEqual(code, 0, err)
        self.assertIn("executor: runs=0", out)
        self.assertIn("counterfactual: 0.0000 usd", out)
        self.assertIn("savings: 0.0000 usd", out)

    def test_savings_rejects_invalid_since(self):
        code, _, err = self.run_cli("savings", "--since", "yesterday")
        self.assertEqual(code, 1)
        self.assertIn("--since", err)


if __name__ == "__main__":
    unittest.main()

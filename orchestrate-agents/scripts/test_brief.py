import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "brief.py")
CONTRACT = os.path.join(ROOT, "templates", "executor-contract.md")
ROUND = "/tmp/claude-1000/orch-engenharia"

VALID_BRIEF = """# Brief: sample

## How I would do it

1. Read the file.
2. Change the line.

## Quality criteria

- Q1: the line changes - evidence: git diff.
- Q2: the suite is green - evidence: last line of the suite.

## What not to do

- Do not merge.

## Final answer

The card in the context format.

```
cd /tmp/x && python3 -m unittest
```
"""


def run_cli(*args):
    result = subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


class BriefTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def read(self, path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def prompt_path(self, brief_path):
        return os.path.splitext(brief_path)[0] + ".prompt.md"


class LintTest(BriefTestBase):
    def test_minimal_valid_brief_passes(self):
        path = self.write("brief.md", VALID_BRIEF)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertNotIn("ERROR:", out)

    def test_plan_missing_is_error(self):
        text = VALID_BRIEF.replace("## How I would do it", "## Notes")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: plan:", out)

    def test_plan_with_one_step_is_error(self):
        text = VALID_BRIEF.replace("1. Read the file.\n2. Change the line.", "1. Read the file.")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: plan:", out)

    def test_quality_criteria_missing_is_error(self):
        text = VALID_BRIEF.replace("## Quality criteria", "## Notes")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: quality-criteria:", out)

    def test_criterion_without_evidence_is_error(self):
        text = VALID_BRIEF.replace(
            "- Q1: the line changes - evidence: git diff.",
            "- Q1: the line changes.",
        )
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: quality-criteria:", out)
        self.assertIn("Q1", out)

    def test_return_format_missing_is_error(self):
        text = VALID_BRIEF.split("## Final answer")[0].replace("card", "").replace("Card", "")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: return-format:", out)

    def test_vague_word_is_warn_and_exit_zero(self):
        text = VALID_BRIEF.replace("## What not to do", "Please ensure the output is adequate.\n\n## What not to do")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: vague-word:", out)
        self.assertNotIn("ERROR:", out)

    def test_eleven_steps_is_warn(self):
        steps = "\n".join(f"{index}. Step {index}." for index in range(1, 12))
        text = VALID_BRIEF.replace("1. Read the file.\n2. Change the line.", steps)
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: plan-length:", out)

    def test_missing_do_not_section_is_warn(self):
        text = VALID_BRIEF.replace("## What not to do", "## Notes")
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: do-not:", out)

    def test_missing_verification_code_block_is_warn(self):
        text = VALID_BRIEF.split("```")[0]
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN: verification:", out)

    def test_accepts_portuguese_and_alternate_headings(self):
        text = """# Brief

### Como eu faria

1. Leia o arquivo.
2. Mude a linha.

### Critérios de qualidade

* Q1: a linha muda - evidência: git diff.
* Q2: a suíte passa - evidência: última linha.

## Não faça

- Não faça merge.

## Retorno

```
cd /tmp/x && python3 -m unittest
```
"""
        path = self.write("brief.md", text)
        code, out, _ = run_cli("lint", path)
        self.assertEqual(code, 0, out)
        self.assertNotIn("ERROR:", out)

    def test_usage_error_on_missing_file(self):
        code, _, err = run_cli("lint", os.path.join(self.dir, "missing.md"))
        self.assertEqual(code, 2)
        self.assertTrue(err)

    def test_round_briefs_of_this_round_lint_clean(self):
        for name in ("brief-E.md", "brief-F.md"):
            path = os.path.join(ROUND, name)
            if not os.path.exists(path):
                continue
            with self.subTest(brief=name):
                code, out, _ = run_cli("lint", path)
                self.assertEqual(code, 0, out)


class BuildTest(BriefTestBase):
    def test_build_writes_marker_contract_and_brief_in_order(self):
        brief = self.write("brief.md", VALID_BRIEF)
        context = self.write("context.md", "# Round context\n\nShared rules.\n")
        code, out, _ = run_cli("build", brief, "--context", context)
        self.assertEqual(code, 0, out)
        expected_path = self.prompt_path(brief)
        self.assertEqual(os.path.realpath(out.strip()), os.path.realpath(expected_path))
        prompt = self.read(expected_path)
        sha = hashlib.sha256(VALID_BRIEF.encode("utf-8")).hexdigest()
        self.assertTrue(
            prompt.startswith(f"<!-- orchestrate-agents:prompt brief-sha256={sha} -->"),
            prompt.splitlines()[0],
        )
        contract = self.read(CONTRACT).strip("\n")
        marker = "<!-- orchestrate-agents:brief -->"
        self.assertIn(contract, prompt)
        self.assertIn("# Round context", prompt)
        self.assertIn(marker, prompt)
        offsets = [
            prompt.index(f"brief-sha256={sha}"),
            prompt.index(contract),
            prompt.index("# Round context"),
            prompt.index(marker),
            prompt.index("## How I would do it"),
        ]
        self.assertEqual(offsets, sorted(offsets), offsets)

    def test_build_honours_out_path(self):
        brief = self.write("brief.md", VALID_BRIEF)
        target = os.path.join(self.dir, "custom.prompt.md")
        code, out, _ = run_cli("build", brief, "--out", target)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(target))
        self.assertIn("custom.prompt.md", out)

    def test_build_with_error_does_not_write(self):
        text = VALID_BRIEF.replace("## How I would do it", "## Notes")
        brief = self.write("brief.md", text)
        code, out, _ = run_cli("build", brief)
        self.assertEqual(code, 1, out)
        self.assertIn("ERROR: plan:", out)
        self.assertFalse(os.path.exists(self.prompt_path(brief)))


class CheckPromptTest(BriefTestBase):
    def build_prompt(self, context=True):
        brief = self.write("brief.md", VALID_BRIEF)
        args = ["build", brief]
        if context:
            args += ["--context", self.write("context.md", "# Round context\n")]
        code, out, _ = run_cli(*args)
        self.assertEqual(code, 0, out)
        return self.prompt_path(brief)

    def test_accepts_generated_prompt(self):
        prompt = self.build_prompt()
        code, out, err = run_cli("check-prompt", prompt)
        self.assertEqual(code, 0, out + err)

    def test_rejects_file_without_marker(self):
        path = self.write("plain.prompt.md", "## How I would do it\n\n1. a\n2. b\n")
        code, _, err = run_cli("check-prompt", path)
        self.assertEqual(code, 1)
        self.assertIn("marker", err)

    def test_rejects_brief_section_edited_without_criteria(self):
        prompt = self.build_prompt()
        text = self.read(prompt)
        head = text.split("<!-- orchestrate-agents:brief -->")[0]
        stripped_brief = "# Brief\n\n## How I would do it\n\n1. Read.\n2. Change.\n"
        self.write(os.path.basename(prompt), head + "<!-- orchestrate-agents:brief -->\n\n" + stripped_brief)
        code, _, err = run_cli("check-prompt", prompt)
        self.assertEqual(code, 1)
        self.assertIn("quality-criteria", err)


class ContractTest(unittest.TestCase):
    def setUp(self):
        with open(CONTRACT, encoding="utf-8") as handle:
            self.contract = handle.read()

    def test_contract_is_bounded_and_has_no_em_dash(self):
        self.assertLessEqual(len(self.contract.splitlines()), 40)
        self.assertEqual(self.contract.count("\u2014"), 0)

    def test_contract_keeps_the_plan_a_recommendation(self):
        self.assertRegex(self.contract, r"(?i)the plan is a recommendation|recommended path, not a cage")
        self.assertRegex(
            self.contract,
            r"(?i)(changing|change) the final state, the scope, (or|and) the criteria (is|are) never yours",
        )

    def test_contract_has_the_ambiguity_rule(self):
        self.assertRegex(self.contract, r"(?i)simplest reversible path")
        self.assertRegex(self.contract, r"(?i)ask one single question")


if __name__ == "__main__":
    unittest.main()

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "hooks", "pre_delegate.py")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import brief

VALID_BRIEF = """# Brief

## How I would do it

1. Open the module and confirm the rule.
2. Change the rule and run the test.

## Quality criteria

- Q1: the rule holds - evidence: the test name and its output.

## Return

Answer with the card.
"""

TOOL = "mcp__t3-code__delegate_task"


def payload(task):
    return json.dumps({"tool_name": TOOL, "tool_input": {"task": task}})


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = self.tmp.name

    def path(self, name):
        return os.path.join(self.folder, name)

    def write_brief(self, name="brief-x.md", text=VALID_BRIEF):
        target = self.path(name)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(text)
        return target

    def build_prompt(self, brief_path, name="brief-x.prompt.md"):
        target = self.path(name)
        brief.build(brief_path, out_path=target)
        return target

    def run_hook(self, stdin_text):
        return subprocess.run(
            [sys.executable, HOOK],
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def assert_passes(self, task):
        result = self.run_hook(payload(task))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def assert_blocks(self, task, reason):
        result = self.run_hook(payload(task))
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn(reason, result.stderr)
        return result

    def test_task_without_brief_passes(self):
        self.assert_passes("Fix the typo in the README of my other project.")

    def test_valid_prompt_passes(self):
        prompt = self.build_prompt(self.write_brief())
        self.assert_passes(f"Read and follow {prompt} and answer with the card.")

    def test_missing_prompt_file_blocks(self):
        self.assert_blocks(
            f"Read and follow {self.path('gone.prompt.md')} before starting.",
            "gone.prompt.md",
        )

    def test_prompt_without_marker_blocks(self):
        target = self.path("manual.prompt.md")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write("# Brief\n\n## How I would do it\n\n1. a\n2. b\n")
        self.assert_blocks(f"Read and follow {target}.", "marker")

    def test_brief_without_prompt_blocks_and_asks_for_build(self):
        brief_path = self.write_brief()
        result = self.assert_blocks(f"Read and follow {brief_path}.", "brief.py build")
        self.assertIn("prompt.md", result.stderr)

    def test_skip_lint_marker_passes(self):
        self.assert_passes(
            f"[orchestrate:skip-lint provider ping] Read and follow {self.path('gone.prompt.md')}."
        )

    def test_invalid_json_passes(self):
        result = self.run_hook("{not json")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_payload_without_task_passes(self):
        for text in ("{}", json.dumps({"tool_name": TOOL}), json.dumps({"tool_input": {"task": 3}})):
            with self.subTest(text=text):
                self.assertEqual(self.run_hook(text).returncode, 0)

    def test_brief_mentioned_next_to_valid_prompt_passes(self):
        brief_path = self.write_brief()
        prompt = self.build_prompt(brief_path)
        self.assert_passes(f"Read and follow {prompt}, built from {brief_path}.")

    def test_backticked_paths_are_checked(self):
        prompt = self.build_prompt(self.write_brief())
        self.assert_passes(f"Read and follow `{prompt}`.")
        self.assert_blocks(f"Read and follow `{self.path('gone.prompt.md')}`.", "gone.prompt.md")


if __name__ == "__main__":
    unittest.main()

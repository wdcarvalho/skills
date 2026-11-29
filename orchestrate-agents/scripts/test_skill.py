import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


def section(text, title):
    match = re.search(rf"^## {re.escape(title)}$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


class SkillModelPolicyTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")
        self.context = read("templates", "context.md")
        self.task = read("templates", "agent-task.md")
        self.readme = read("README.md")

    def test_section_1_is_the_model_policy(self):
        self.assertIn("## 1. Roles and models", self.skill)
        self.assertTrue(section(self.skill, "1. Roles and models"))

    def test_head_is_the_most_intelligent_and_not_downgraded(self):
        roles = section(self.skill, "1. Roles and models")
        self.assertRegex(roles, r"[Tt]he head[^\n]*most intelligent")
        self.assertRegex(roles, r"[Nn]ever downgrade the head")

    def test_executor_tiers_are_chosen_by_task(self):
        roles = section(self.skill, "1. Roles and models")
        for tier in ("cheapest reliable", "cheap", "mid", "strongest executor below the head"):
            with self.subTest(tier=tier):
                self.assertIn(tier, roles)
        self.assertIn("Read the difficulty from the brief", roles)

    def test_same_provider_examples(self):
        roles = section(self.skill, "1. Roles and models")
        self.assertIn("Opus 5.5", roles)
        self.assertIn("Sonnet", roles)
        self.assertIn("Haiku", roles)

    def test_other_provider_example(self):
        roles = section(self.skill, "1. Roles and models")
        self.assertIn("DeepSeek", roles)
        self.assertIn("opencode", roles)

    def test_provider_and_model_go_together(self):
        roles = section(self.skill, "1. Roles and models")
        self.assertIn("--provider", roles)
        self.assertIn("--model", roles)

    def test_failed_pair_stops_the_wave_and_never_falls_back(self):
        roles = section(self.skill, "1. Roles and models")
        self.assertIn("stop the wave", roles)
        self.assertIn("never fall back to the head's model", roles)

    def test_no_hardcoded_default_executor_model(self):
        for name, text in (("SKILL.md", self.skill), ("README.md", self.readme)):
            with self.subTest(file=name):
                self.assertNotRegex(text, r"claude-[a-z]+-\d")
                self.assertNotIn("claude-sonnet-5-5", text)

    def test_launch_requires_explicit_provider_and_model(self):
        launching = section(self.skill, "11. Launching and tracking agents")
        self.assertIn("Pass provider and model explicitly", launching)
        self.assertIn("inherit neither from the main session", launching)
        self.assertIn("Record each agent's ID, provider, and model", launching)

    def test_context_template_carries_the_models_of_the_round(self):
        self.assertIn("## Models of the round", self.context)
        self.assertIn("the most intelligent of the round", self.context)
        self.assertRegex(self.context, r"tier `<cheap\|mid\|strong>`")
        self.assertIn("another provider", self.context)

    def test_executor_escalates_instead_of_guessing(self):
        self.assertIn("needs decision", self.task)
        self.assertIn("more than your model or your tools can do", self.task)

    def test_readme_documents_the_choice(self):
        self.assertIn("## Choosing the head and the executors", self.readme)
        self.assertIn("DeepSeek V4.1 Flash", self.readme)


if __name__ == "__main__":
    unittest.main()

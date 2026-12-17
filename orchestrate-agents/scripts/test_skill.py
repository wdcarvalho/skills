import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import brief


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

    def test_head_writes_the_brief_as_the_doer(self):
        brief = section(self.skill, "3. Writing the brief")
        self.assertIn("### Write it as the one who would do it", brief)
        self.assertIn("as if you were about to do the task yourself", brief)
        self.assertIn("only the execution is the executor's", brief)
        self.assertIn("The executor inherits your reasoning, not your context", brief)
        self.assertIn("go back to diagnosis instead of delegating the thinking", brief)

    def test_role_briefs_carry_the_heads_plan(self):
        expected = {
            "brief-implementation.md": "## How I would do it",
            "brief-correction.md": "## How I would do it",
            "brief-tester.md": "## How I would break it",
            "brief-reviewer.md": "## How I would review it",
            "brief-closing-and-pr.md": "Where I, the head, expect this close to break",
        }
        for name, heading in expected.items():
            with self.subTest(template=name):
                self.assertIn(heading, read("templates", name))
        self.assertIn('"How I would do it"', self.task)

    def test_readme_documents_the_choice(self):
        self.assertIn("## Choosing the head and the executors", self.readme)
        self.assertIn("DeepSeek V4.1 Flash", self.readme)


class SkillQualityGateTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")
        self.context = read("templates", "context.md")
        self.task = read("templates", "agent-task.md")

    def test_brief_carries_quality_criteria(self):
        brief = section(self.skill, "3. Writing the brief")
        self.assertIn("quality criteria, numbered Q1, Q2", brief)
        self.assertIn("reading only the card and the report", brief)

    def test_head_gate_section_exists_and_judges_the_evidence(self):
        gate = section(self.skill, "5b. Head quality gate")
        self.assertTrue(gate)
        self.assertIn("met, unmet, or unverifiable", gate)
        self.assertIn("Missing evidence counts as unmet", gate)

    def test_gate_relaunches_a_correction_brief(self):
        gate = section(self.skill, "5b. Head quality gate")
        self.assertIn("templates/brief-correction.md", gate)
        self.assertIn("name the failed criterion", gate)
        self.assertIn("required final state", gate)

    def test_gate_caps_corrections_and_never_fixes_itself(self):
        gate = section(self.skill, "5b. Head quality gate")
        self.assertIn("two per item", gate)
        self.assertIn("one tier up", gate)
        self.assertIn("never corrects the defect itself", gate)
        self.assertIn("read-only agents", gate)
        corrections = section(self.skill, "6. Corrections")
        self.assertIn("two corrections per item", corrections)

    def test_run_record_documents_criteria_met(self):
        feedback = section(self.skill, "12. Harness feedback")
        self.assertIn("criteria_met", feedback)

    def test_every_role_brief_has_the_quality_criteria_section(self):
        for name in (
            "brief-implementation.md",
            "brief-tester.md",
            "brief-reviewer.md",
            "brief-correction.md",
            "brief-closing-and-pr.md",
        ):
            with self.subTest(template=name):
                text = read("templates", name)
                self.assertIn("## Quality criteria", text)
                self.assertIn("Q1:", text)
                self.assertIn("evidence:", text)

    def test_correction_brief_names_the_failed_criterion(self):
        correction = read("templates", "brief-correction.md")
        self.assertIn("Failed criterion:", correction)
        self.assertIn("Missing or contradicting evidence:", correction)
        self.assertIn("Required final state:", correction)

    def test_card_carries_the_criteria_line(self):
        self.assertIn("criteria: Q1 ok, Q2 fail", self.context)
        self.assertIn("criteria", self.task)


class SkillLeverageAndHookTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")
        self.task = read("templates", "agent-task.md")
        self.readme = read("README.md")

    def test_purpose_is_the_first_section_and_names_the_trade(self):
        self.assertIn("## Purpose", self.skill)
        purpose = section(self.skill, "Purpose")
        self.assertIn("most out of a cheap model", purpose)
        self.assertIn("most intelligent", purpose)
        self.assertRegex(purpose, r"[Ii]mprove the brief")
        self.assertIn("report.py leverage", purpose)

    def test_section_3_builds_the_prompt_before_the_launch(self):
        brief = section(self.skill, "3. Writing the brief")
        self.assertIn("scripts/brief.py build", brief)
        self.assertIn("templates/executor-contract.md", brief)
        self.assertIn("`.prompt.md`", brief)
        self.assertIn("ERROR blocks the build", brief)
        self.assertIn("WARN is for the head to judge", brief)
        self.assertIn("The lint is not a cage", brief)
        self.assertIn("change the route, never the final state", brief)

    def test_section_11_names_the_hook_and_the_escape(self):
        launching = section(self.skill, "11. Launching and tracking agents")
        self.assertIn("hooks/pre_delegate.py", launching)
        self.assertIn("mcp__t3-code__delegate_task", launching)
        self.assertIn("[orchestrate:skip-lint <reason>]", launching)
        self.assertIn("~/.claude/settings.json", launching)
        self.assertIn("brief.py build", launching)

    def test_section_12_records_what_leverage_needs(self):
        feedback = section(self.skill, "12. Harness feedback")
        for field in ("`item`", "`attempt`", "`escalated`"):
            with self.subTest(field=field):
                self.assertIn(field, feedback)
        self.assertIn("report.py leverage", feedback)
        self.assertIn("section 1", feedback)

    def test_sections_are_not_renumbered(self):
        headings = re.findall(r"^## (\d+[a-z]?\..*)$", self.skill, re.MULTILINE)
        self.assertEqual(
            headings,
            [
                "0. Choosing the mode",
                "1. Roles and models",
                "2. Context economy",
                "3. Writing the brief",
                "4. Waves",
                "5. Verification by someone who did not write it",
                "5b. Head quality gate",
                "6. Corrections",
                "7. Work that is not lost",
                "8. Fixed rules in every brief",
                "9. Documentation and decisions",
                "10. Each turn",
                "11. Launching and tracking agents",
                "12. Harness feedback",
            ],
        )

    def test_agent_task_sends_the_built_prompt(self):
        self.assertIn("Read and follow <brief path>.prompt.md", self.task)
        self.assertIn("Three-line summary", self.task)

    def test_every_brief_template_passes_the_lint(self):
        folder = os.path.join(ROOT, "templates")
        names = sorted(name for name in os.listdir(folder) if name.startswith("brief-") and name.endswith(".md"))
        self.assertTrue(names)
        for name in names:
            with self.subTest(template=name):
                findings = brief.lint_text(read("templates", name))
                errors = [finding.render() for finding in findings if finding.level == "ERROR"]
                self.assertEqual(errors, [])

    def test_readmes_document_the_hook_and_the_leverage(self):
        self.assertIn("hooks/pre_delegate.py", self.readme)
        self.assertIn("leverage", self.readme)
        root_readme = os.path.join(ROOT, "..", "README.md")
        if not os.path.isfile(root_readme):
            self.skipTest("root README only exists in the repository")
        self.assertIn("hooks/pre_delegate.py", read("..", "README.md"))
        self.assertIn("leverage", read("..", "README.md"))


class SkillUsageAndSavingsTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")

    def test_section_12_captures_usage_per_run(self):
        feedback = section(self.skill, "12. Harness feedback")
        self.assertIn("usage.py executor", feedback)
        self.assertIn("--usage-thread", feedback)
        self.assertIn("usage_json", feedback)
        self.assertIn("not_captured", feedback)

    def test_section_12_records_the_head_and_measures_savings(self):
        feedback = section(self.skill, "12. Harness feedback")
        self.assertIn("usage.py head", feedback)
        self.assertIn("role `head`", feedback)
        self.assertIn("report.py savings", feedback)
        self.assertIn("estimate, not realized savings", feedback)

    def test_section_12_says_tokens_are_the_primary_metric(self):
        feedback = section(self.skill, "12. Harness feedback")
        self.assertIn("Tokens are the primary metric", feedback)
        self.assertIn("cost_source", feedback)


class SkillModeChoiceTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")
        self.context = read("templates", "context.md")
        self.readme = read("README.md")

    def test_section_0_lists_the_six_modes(self):
        modes = section(self.skill, "0. Choosing the mode")
        for mode in (
            "A. Best of N",
            "B. Fan-out",
            "C. Reviews by focus",
            "D. Hypotheses",
            "E. QA matrix",
            "F. Coupled feature",
        ):
            with self.subTest(mode=mode):
                self.assertIn(mode, modes)

    def test_section_0_comes_before_the_roles(self):
        self.assertLess(self.skill.index("## 0. Choosing the mode"), self.skill.index("## 1. Roles and models"))

    def test_parallel_needs_independence_a_check_and_a_trivial_merge(self):
        modes = section(self.skill, "0. Choosing the mode")
        self.assertIn("the units do not depend on each other", modes)
        self.assertIn("automatic pass or fail check", modes)
        self.assertIn("merging is trivial or a choice by score", modes)
        self.assertIn("Do not split the core of a coupled feature", modes)

    def test_best_of_n_requires_a_scoring_script(self):
        modes = section(self.skill, "0. Choosing the mode")
        self.assertIn("Use mode A only with a scoring script", modes)

    def test_ambiguous_request_asks_the_user_before_launching(self):
        modes = section(self.skill, "0. Choosing the mode")
        self.assertIn("ask the user one question before launching anything", modes)
        self.assertIn("your recommendation first", modes)

    def test_context_and_readme_carry_the_mode(self):
        self.assertIn("## Mode of the round", self.context)
        self.assertLess(self.context.index("## Mode of the round"), self.context.index("## Models of the round"))
        self.assertIn("## Choosing the mode", self.readme)

    def test_description_triggers_on_parallel_agents(self):
        frontmatter = self.skill.split("---")[1]
        self.assertIn("run several agents in parallel", frontmatter)


if __name__ == "__main__":
    unittest.main()

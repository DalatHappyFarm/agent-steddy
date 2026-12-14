import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import project_config  # noqa: E402
import subagent_start  # noqa: E402
from hook_runner import run_hook, write_config  # noqa: E402

GATES = project_config.DEFAULT_REMINDER


def start(agent, config=None):
    """The text the hook gives a subagent of this type, None when it gives none."""
    return subagent_start.context({"hook_event_name": "SubagentStart", "agent_id": "a1", "agent_type": agent}, {**project_config.DEFAULTS, **(config or {})})


class Who(unittest.TestCase):
    def test_every_type_is_guided_by_default_and_gets_the_seven_gates_although_the_reminder_is_off(self):
        self.assertEqual(project_config.DEFAULTS["guided"], {"agents": ["*"]})
        self.assertFalse(project_config.DEFAULTS["reminder"]["enabled"])  # the switch of the main session only
        for agent in ["general-purpose", "acme-web", "my-reviewer", "agent-steddy:implementer"]:
            self.assertEqual(start(agent), GATES, agent)
        for gate in ["1 Intake", "2 Recall", "3 Shape", "4 Act", "5 Prove", "6 Record", "7 Deliver"]:
            self.assertIn(gate, GATES)

    def test_the_built_in_read_only_types_are_never_guided(self):
        self.assertEqual(subagent_start.BUILT_IN, ("Explore", "Plan", "statusline-setup", "claude-code-guide"))
        for agent in subagent_start.BUILT_IN:
            self.assertIsNone(start(agent), agent)
            self.assertIsNone(start(agent, {"guided": {"agents": [agent]}}), agent)  # not even when a pattern names them
        self.assertEqual(start("explore"), GATES)  # the names are exact, like agent types

    def test_guided_agents_are_fnmatch_patterns_on_the_agent_type(self):
        config = {"guided": {"agents": ["acme-*", "plugin:*"]}}
        self.assertEqual(start("acme-web", config), GATES)
        self.assertEqual(start("plugin:builder", config), GATES)
        for agent in ["general-purpose", "my-acme-web", "ACME-web", "Acme-web"]:
            self.assertIsNone(start(agent, config), agent)
        self.assertIsNone(start("acme-web", {"guided": {"agents": []}}))

    def test_a_setting_of_the_wrong_type_is_read_as_the_default(self):
        for config in [{"guided": "no"}, {"guided": {"agents": "acme-*"}}, {"guided": {"agents": None}}]:
            self.assertEqual(start("acme-web", config), GATES, config)
        self.assertEqual(start("acme-web", {"guided": {"agents": [3, None, "acme-*"]}}), GATES)  # a bad entry is skipped
        self.assertIsNone(start("general-purpose", {"guided": {"agents": [3, None, "acme-*"]}}))

    def test_no_agent_type_means_no_text(self):
        for data in [{}, {"agent_type": ""}, {"agent_type": None}, {"agent_type": 5}, {"agent_type": ["x"]}]:
            self.assertIsNone(subagent_start.context(data, project_config.DEFAULTS), data)


class Text(unittest.TestCase):
    def test_the_project_text_replaces_the_gates_and_an_empty_text_adds_nothing(self):
        self.assertEqual(start("acme-web", {"reminder": {"enabled": False, "text": "Read docs/gates.md first."}}), "Read docs/gates.md first.")
        for text in ["", "  \n "]:
            self.assertIsNone(start("acme-web", {"reminder": {"text": text}}), text)
        self.assertEqual(start("acme-web", {"reminder": {"text": 5}}), GATES)  # a wrong type is the default

    def test_the_text_is_cut_to_what_claude_code_takes_from_one_hook(self):
        self.assertEqual(len(start("acme-web", {"reminder": {"text": "x" * 20_000}})), 10_000)
        self.assertEqual(subagent_start.LIMIT, 10_000)


class Hook(unittest.TestCase):
    """The script as Claude Code runs it."""

    INPUT = {"hook_event_name": "SubagentStart", "session_id": "s1", "agent_id": "a1", "agent_type": "acme-web"}

    def test_a_guided_agent_gets_the_gates_as_the_context_of_the_start_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = run_hook("subagent_start.py", self.INPUT, tmp)
            self.assertEqual(out, {"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": GATES}})

    def test_a_read_only_built_in_agent_gets_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(run_hook("subagent_start.py", {**self.INPUT, "agent_type": "Explore"}, tmp))

    def test_the_project_config_decides_who_and_what(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_config(tmp, {"guided": {"agents": ["acme-*"]}, "reminder": {"text": "Gates: see docs/gates.md"}})
            self.assertEqual(run_hook("subagent_start.py", self.INPUT, tmp)["hookSpecificOutput"]["additionalContext"], "Gates: see docs/gates.md")
            self.assertIsNone(run_hook("subagent_start.py", {**self.INPUT, "agent_type": "general-purpose"}, tmp))

    def test_it_fails_open_with_a_broken_config_or_broken_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            for config in [["not", "an", "object"], {"guided": 3}, {"reminder": 3}]:
                write_config(tmp, config)
                self.assertEqual(run_hook("subagent_start.py", self.INPUT, tmp)["hookSpecificOutput"]["additionalContext"], GATES, config)
            for raw in ["", "not json", "[]", "null", json.dumps({"agent_type": {"a": 1}})]:
                self.assertIsNone(run_hook("subagent_start.py", None, tmp, raw=raw), raw)


if __name__ == "__main__":
    unittest.main()

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import local_state  # noqa: E402
import turn_meter  # noqa: E402
from hook_runner import run_hook, write_config  # noqa: E402
from test_meter import PREFIX, entry, put_pending, put_rows, repo, row, transcript, usage  # noqa: E402

# the keys of a PostToolBatch input, as checked live on Claude Code 2.1.346
INPUT = {"hook_event_name": "PostToolBatch", "session_id": "s1", "cwd": "/x", "effort": "high", "model": "haiku", "permission_mode": "default", "prompt_id": "p1",
         "context_window": {"context_window_size": 1_000_000}, "tool_calls": [{"tool_name": "Bash", "tool_input": {"command": "ls"}, "tool_use_id": "t1", "tool_response": "a"}]}


def batch(root, folder, **extra):
    """The hook output for a PostToolBatch input whose transcript holds one turn of 48k tokens."""
    data = {**INPUT, "transcript_path": transcript(folder, entry("user"), entry(usage=usage(2, 47_000, 1_000))), **extra}
    return run_hook("turn_meter.py", data, root)


class Output(unittest.TestCase):
    def test_the_main_thread_gets_the_meter_line_with_the_window_as_context_of_the_batch_event(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            out = batch(root, folder)
            self.assertEqual(list(out), ["hookSpecificOutput"])
            self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolBatch")
            self.assertRegex(out["hookSpecificOutput"]["additionalContext"],
                             r"^agent-steddy meter: context 48k / 1000k tokens \| bash this session: 0 runs, 0 failed \| branch main, 0 uncommitted files$")

    def test_without_a_window_the_context_part_is_as_it_is_at_the_prompt(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            for window in ({}, {"context_window_size": None}, "1000000", None):
                text = batch(root, folder, context_window=window)["hookSpecificOutput"]["additionalContext"]
                self.assertTrue(text.startswith(PREFIX + "context 48k tokens | "), (window, text))
            data = {key: value for key, value in INPUT.items() if key != "context_window"}
            data["transcript_path"] = transcript(folder, entry(usage=usage(2, 70_000)))
            self.assertTrue(run_hook("turn_meter.py", data, root)["hookSpecificOutput"]["additionalContext"].startswith(PREFIX + "context 70k tokens | "))

    def test_the_usage_of_the_newest_turn_is_the_number(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            path = transcript(folder, entry(usage=usage(2, 30_000)), entry("user"), entry(usage=usage(2, 90_000)), entry("user"))
            out = run_hook("turn_meter.py", {**INPUT, "transcript_path": path}, root)
            self.assertIn("context 90k / 1000k tokens", out["hookSpecificOutput"]["additionalContext"])

    def test_a_subagent_gets_nothing(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            self.assertIsNone(batch(root, folder, agent_id="a1", agent_type="acme-web"))
            self.assertIsNone(batch(root, folder, agent_id="a1"))
            self.assertIsNotNone(batch(root, folder, agent_id=""))  # no agent, as in the main thread
            self.assertIsNotNone(batch(root, folder, agent_id=None))

    def test_the_meter_switch_turns_the_hook_off(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            write_config(root, {"meter": {"enabled": False}})
            self.assertIsNone(batch(root, folder))
            write_config(root, {"meter": {"enabled": True}})
            self.assertIsNotNone(batch(root, folder))

    def test_the_session_picks_the_bash_rows_and_the_verify_result(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            write_config(root, {"verifyCommand": "make verify"})
            put_rows(root, row(), row(cmd="make verify", status="fail", ended_minutes_ago=0), row(session="s2"), row(agent_id="a9"))
            put_pending(root, "add the page", 7)
            text = batch(root, folder)["hookSpecificOutput"]["additionalContext"]
            self.assertRegex(text, r"^agent-steddy meter: context 48k / 1000k tokens \| task add the page \d+ min \| bash this session: 2 runs, 1 failed \| verify: last run \d+ min ago, failed \| branch main, 1 uncommitted file$")

    def test_it_adds_no_learning_loop_line_and_no_lessons_and_leaves_the_clock_alone(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            write_config(root, {"recall": {"prompt": True}, "reminder": {"enabled": True}})
            lessons = root / "docs" / "agents" / "lessons.md"
            lessons.parent.mkdir(parents=True)
            lessons.write_text("## 2026-12-01 - a task - roles: web\n- Rule [commit-by-path]: commit by path\n  - When: about to stage and commit files\n"
                               "## 2026-12-02 - b task - roles: web\n- Rule [commit-by-path]: commit by path\n  - When: about to stage and commit files\n", encoding="utf-8")
            text = batch(root, folder, prompt="commit the files by path")["hookSpecificOutput"]["additionalContext"]
            self.assertEqual(len(text.splitlines()), 1, text)  # the meter line only: no reminder text, no Learning loop line, no lessons
            self.assertNotIn("Learning loop", text)
            self.assertFalse((local_state.state_dir(root) / local_state.PENDING).exists())  # no clock started
            put_pending(root, "add the page", 7)
            before = (local_state.state_dir(root) / local_state.PENDING).read_text(encoding="utf-8")
            batch(root, folder)
            self.assertEqual((local_state.state_dir(root) / local_state.PENDING).read_text(encoding="utf-8"), before)

    def test_it_prints_nothing_when_no_part_is_known(self):
        with tempfile.TemporaryDirectory() as folder:
            data = {**INPUT, "transcript_path": transcript(folder)}
            self.assertIsNone(run_hook("turn_meter.py", data, folder))  # no git, no state, no usage in the transcript


class FailOpen(unittest.TestCase):
    def test_broken_input_or_config_never_raises_and_prints_nothing_or_the_line(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            for raw in ["", "not json", "[]", "null", "5", '"x"', json.dumps({"agent_id": ["a"]})]:
                self.assertIsNone(run_hook("turn_meter.py", None, root, raw=raw), raw)
            for field in ("session_id", "transcript_path"):
                for value in (5, ["x"], {"a": 1}, None):
                    run_hook("turn_meter.py", {**INPUT, field: value}, root)  # exits 0
            for config in (["not", "an", "object"], {"meter": 3}, {"meter": {"enabled": "yes"}}):
                write_config(root, config)
                run_hook("turn_meter.py", {**INPUT, "transcript_path": transcript(folder, entry(usage=usage(2, 5_000)))}, root)

    def test_output_is_none_for_input_that_is_not_an_object(self):
        for data in (None, [], "x", 5):
            self.assertIsNone(turn_meter.output(data, ".", {}), data)


if __name__ == "__main__":
    unittest.main()

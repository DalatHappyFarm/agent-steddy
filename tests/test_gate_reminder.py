import contextlib
import datetime as dt
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gate_reminder  # noqa: E402
import local_state  # noqa: E402
import project_config  # noqa: E402
from hook_runner import git, make_repo, run_hook, write_config  # noqa: E402

NOW = dt.datetime(2026, 10, 29, 17, 40, 2)
STAMP = "2026-10-29T17:40:02"
# a guided main session as 0.7 ran every session: the gates and the recalled lessons, no meter
GUIDED = {"reminder": {"enabled": True, "text": project_config.DEFAULT_REMINDER}, "recall": {"prompt": True}, "meter": {"enabled": False}}
METER = "agent-steddy meter: "


def guided(root):
    return {**project_config.load(root), **GUIDED}


@contextlib.contextmanager
def repo():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp).resolve()
        make_repo(root)
        yield root


def pending_file(root):
    return local_state.state_dir(root) / local_state.PENDING


def pending(root):
    return json.loads(pending_file(root).read_text())


def put_pending(root, task, start):
    pending_file(root).parent.mkdir(parents=True, exist_ok=True)
    pending_file(root).write_text(json.dumps({"task": task, "start": start}))


def ago(hours):
    return (NOW - dt.timedelta(hours=hours)).isoformat(timespec="seconds")


class Reminder(unittest.TestCase):
    def test_the_default_adds_no_reminder_text_and_a_guided_project_gets_the_seven_gates(self):
        self.assertIsNone(gate_reminder.reminder(project_config.load("/nonexistent")))
        output = gate_reminder.reminder({"reminder": {"enabled": True}})
        self.assertEqual(output, {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": project_config.DEFAULT_REMINDER}})
        for gate in ["1 Intake", "2 Recall", "3 Shape", "4 Act", "5 Prove", "6 Record", "7 Deliver"]:
            self.assertIn(gate, project_config.DEFAULT_REMINDER)

    def test_the_project_text_replaces_the_default(self):
        self.assertEqual(gate_reminder.reminder({"reminder": {"enabled": True, "text": "Read AGENTS.md first."}})["hookSpecificOutput"]["additionalContext"], "Read AGENTS.md first.")

    def test_the_reminder_can_be_turned_off_or_emptied(self):
        for config in [{"reminder": {"enabled": False}}, {"reminder": {"enabled": True, "text": ""}}, {"reminder": {"enabled": True, "text": "  \n"}}]:
            self.assertIsNone(gate_reminder.reminder(config), config)

    def test_wrongly_typed_settings_are_read_as_the_defaults(self):
        for config in [{"reminder": "off"}, {"reminder": {"enabled": "yes"}}, {"reminder": {"enabled": 1}}, {"reminder": {"text": 5}}]:
            self.assertIsNone(gate_reminder.reminder(config), config)  # the default is off
        for config in [{"reminder": {"enabled": True, "text": 5}}, {"reminder": {"enabled": True, "text": None}}]:
            self.assertEqual(gate_reminder.reminder(config)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER, config)


LINE = "Learning loop: {n} rule(s) seen twice and not promoted ({keys}); run agent-steddy lessons check."


def lessons_file(root, *keys, path="docs/agents/lessons.md"):
    """A lessons file with two entries for each key."""
    text = "# Lessons\n\n"
    for day, key in [(day, key) for key in keys for day in (1, 2)]:
        text += f"## 2026-10-0{day} - task {key} {day} - roles: web\n- Worked: w\n- Exposed: e\n- Rule [{key}]: r\n\n"
    target = pathlib.Path(root) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


class LearningLoopLine(unittest.TestCase):
    def test_a_due_rule_adds_one_line_after_the_reminder_text(self):
        cases = [(["a"], "a"), (["a", "b", "c"], "a, b, c"), (["a", "b", "c", "d"], "a, b, c, ...")]
        for keys, shown in cases:
            with repo() as root:
                lessons_file(root, *keys)
                text = gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"]
                self.assertEqual(text, project_config.DEFAULT_REMINDER + "\n" + LINE.format(n=len(keys), keys=shown), keys)

    def test_nothing_is_added_when_no_rule_is_due_or_there_is_no_lessons_file(self):
        with repo() as root:
            self.assertEqual(gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)
            (root / "docs/agents").mkdir(parents=True)
            (root / "docs/agents/lessons.md").write_text("# Lessons\n\n## 2026-10-01 - t - roles: web\n- Rule [a]: r\n\n## 2026-10-02 - u - roles: web\n- Rule: none\n")
            self.assertEqual(gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)
            lessons_file(root, "a")
            (root / "docs/agents/lessons.md").write_text((root / "docs/agents/lessons.md").read_text().replace("Rule [a]: r\n", "Rule [a]: r [promoted -> docs/agents/roles/web.md]\n"))
            self.assertNotIn("Learning loop", gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"])

    def test_a_promoted_rule_recorded_again_adds_the_line_until_it_has_an_eval_case(self):
        with repo() as root:
            lessons_file(root, "a")
            path = root / "docs/agents/lessons.md"
            path.write_text(path.read_text().replace("Rule [a]: r\n\n## 2026-10-02", "Rule [a]: r [promoted -> docs/agents/walls.md]\n\n## 2026-10-02"))
            text = gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"]
            self.assertTrue(text.endswith("\nLearning loop: 1 rule(s) broken after promotion (a); run agent-steddy lessons check."), text)
            (root / "docs/agents/evals").mkdir()
            (root / "docs/agents/evals/a.md").write_text("- Key: a\n- Kind: seen\n- Check: true\n")
            self.assertEqual(gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)

    def test_the_line_needs_the_reminder_or_the_meter_to_be_on_and_comes_once_after_them(self):
        with repo() as root:
            lessons_file(root, "a")
            for config in [{"reminder": {"enabled": False}}, {"reminder": {"enabled": True, "text": ""}}]:
                self.assertIsNone(gate_reminder.reminder({**project_config.DEFAULTS, **config, "meter": {"enabled": False}}, root), config)
            meter_only = gate_reminder.reminder({**project_config.DEFAULTS}, root)["hookSpecificOutput"]["additionalContext"].split("\n")
            self.assertEqual((meter_only[0].startswith(METER), meter_only[1:]), (True, [LINE.format(n=1, keys="a")]))
            both = gate_reminder.reminder({**project_config.DEFAULTS, "reminder": GUIDED["reminder"]}, root)["hookSpecificOutput"]["additionalContext"].split("\n")
            self.assertEqual((both[0], both[1].startswith(METER), both[2:]), (project_config.DEFAULT_REMINDER, True, [LINE.format(n=1, keys="a")]))

    def test_the_project_text_and_the_lessons_path_come_from_the_config(self):
        with repo() as root:
            lessons_file(root, "a", path="notes/l.md")
            config = {**GUIDED, "reminder": {"enabled": True, "text": "Read AGENTS.md first."}, "records": {"lessons": "notes/l.md"}}
            write_config(root, config)
            out = run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit"}, root)
            self.assertEqual(out["hookSpecificOutput"]["additionalContext"], "Read AGENTS.md first.\n" + LINE.format(n=1, keys="a"))

    def test_the_hook_prints_the_line_and_still_prints_the_reminder_when_the_lessons_file_is_malformed(self):
        with repo() as root:
            write_config(root, GUIDED)
            lessons_file(root, "a", "b")
            out = run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit"}, root)
            self.assertEqual(out["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER + "\n" + LINE.format(n=2, keys="a, b"))
            path = root / "docs/agents/lessons.md"
            for content in [b"\xff\xfe\x00 not utf-8", b"## \n- Rule [: \n```", b"", b"\x00" * 50]:
                path.write_bytes(content)
                out = run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit"}, root)
                self.assertEqual(out["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER, content)
            path.unlink()
            path.mkdir()  # a folder where the file should be
            self.assertEqual(run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit"}, root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)

    def test_a_failure_while_reading_the_lessons_is_ignored(self):
        with repo() as root:
            with mock.patch.object(gate_reminder.lessons, "nudge", side_effect=RuntimeError("boom")):
                self.assertEqual(gate_reminder.reminder(guided(root), root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)

    def test_the_line_does_not_start_or_change_the_task_clock(self):
        with repo() as root:
            lessons_file(root, "a")
            run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit"}, root)
            self.assertTrue(pending(root)["task"].startswith("auto 20"))


class Clock(unittest.TestCase):
    def test_a_prompt_with_no_pending_task_starts_an_auto_task_at_the_prompt_time(self):
        with repo() as root:
            self.assertTrue(gate_reminder.start_clock(root, NOW))
            self.assertEqual(pending(root), {"task": f"auto {STAMP}", "start": STAMP})

    def test_a_pending_task_is_never_replaced(self):
        with repo() as root:
            put_pending(root, "real task", ago(30))  # a named task, however old
            self.assertFalse(gate_reminder.start_clock(root, NOW))
            self.assertEqual(pending(root), {"task": "real task", "start": ago(30)})

    def test_a_recent_auto_start_is_kept_so_the_first_prompt_stays_the_prompt_time(self):
        with repo() as root:
            put_pending(root, f"auto {ago(11)}", ago(11))
            self.assertFalse(gate_reminder.start_clock(root, NOW))
            self.assertEqual(pending(root)["start"], ago(11))

    def test_an_auto_start_older_than_twelve_hours_is_replaced(self):
        with repo() as root:
            put_pending(root, f"auto {ago(13)}", ago(13))
            self.assertTrue(gate_reminder.start_clock(root, NOW))
            self.assertEqual(pending(root), {"task": f"auto {STAMP}", "start": STAMP})

    def test_an_unreadable_clock_is_replaced(self):
        for text in ["{not json", "[1]", ""]:
            with repo() as root:
                pending_file(root).parent.mkdir(parents=True)
                pending_file(root).write_text(text)
                self.assertTrue(gate_reminder.start_clock(root, NOW), text)
                self.assertEqual(pending(root)["start"], STAMP)

    def test_every_worktree_writes_to_the_clock_of_the_main_checkout(self):
        with repo() as root, tempfile.TemporaryDirectory() as other:
            worktree = pathlib.Path(other).resolve() / "wt"
            git(root, "worktree", "add", "-q", str(worktree), "-b", "side")
            gate_reminder.start_clock(worktree, NOW)
            self.assertEqual(pending(root)["start"], STAMP)
            self.assertFalse(gate_reminder.start_clock(root, NOW))  # the main checkout sees the same clock

    def test_with_no_state_folder_there_is_no_clock(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": ""}):
            self.assertFalse(gate_reminder.start_clock(tmp, NOW))
            self.assertEqual(os.listdir(tmp), [])


class Hook(unittest.TestCase):
    """The script as Claude Code runs it."""

    PROMPT = {"hook_event_name": "UserPromptSubmit", "prompt": "fix the build"}

    def test_it_prints_the_reminder_and_starts_the_clock(self):
        with repo() as root:
            write_config(root, GUIDED)
            out = run_hook("gate_reminder.py", self.PROMPT, root)
            self.assertEqual(out["hookSpecificOutput"], {"hookEventName": "UserPromptSubmit", "additionalContext": project_config.DEFAULT_REMINDER})
            self.assertTrue(pending(root)["task"].startswith("auto 20"))
            first = pending(root)
            run_hook("gate_reminder.py", self.PROMPT, root)  # the second prompt of the same task keeps the first start
            self.assertEqual(pending(root), first)

    def test_the_project_config_decides_the_text_and_whether_there_is_one(self):
        with repo() as root:
            write_config(root, {**GUIDED, "reminder": {"enabled": True, "text": "Gates: see docs/gates.md"}})
            self.assertEqual(run_hook("gate_reminder.py", self.PROMPT, root)["hookSpecificOutput"]["additionalContext"], "Gates: see docs/gates.md")
            write_config(root, {**GUIDED, "reminder": {"enabled": False}})
            self.assertIsNone(run_hook("gate_reminder.py", self.PROMPT, root))

    def test_the_clock_starts_even_when_the_reminder_and_the_meter_are_off(self):
        with repo() as root:
            write_config(root, {"reminder": {"enabled": False}, "meter": {"enabled": False}})
            self.assertIsNone(run_hook("gate_reminder.py", self.PROMPT, root))
            self.assertTrue(pending(root)["task"].startswith("auto 20"))

    def test_a_task_notification_gets_the_reminder_and_starts_no_clock(self):
        with repo() as root:
            write_config(root, GUIDED)
            for prompt in ["<task-notification>\n<task-id>b5nmj1xtq</task-id>\n<status>completed</status>", "\n  <task-notification>x"]:
                out = run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit", "prompt": prompt}, root)
                self.assertEqual(out["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)
                self.assertFalse(pending_file(root).exists(), prompt)
            run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit", "prompt": "a prompt that quotes <task-notification> later"}, root)
            self.assertTrue(pending(root)["task"].startswith("auto 20"))  # only a turn that starts with the tag is a notification

    def test_a_notification_keeps_the_start_of_a_running_auto_task(self):
        with repo() as root:
            write_config(root, GUIDED)
            run_hook("gate_reminder.py", self.PROMPT, root)
            first = pending(root)
            run_hook("gate_reminder.py", {"hook_event_name": "UserPromptSubmit", "prompt": "<task-notification>done</task-notification>"}, root)
            self.assertEqual(pending(root), first)

    def test_the_lessons_that_match_the_prompt_follow_the_reminder_even_when_it_is_off(self):
        with repo() as root:
            write_config(root, GUIDED)
            (root / "docs/agents").mkdir(parents=True)
            (root / "docs/agents/lessons.md").write_text("## 2026-10-01 - t - roles: web\n- Rule [clear-the-cache]: clear the cache in CI\n  - When: a CI build fails after a dependency changed\n")
            prompt = {"hook_event_name": "UserPromptSubmit", "prompt": "the CI build fails again"}
            text = run_hook("gate_reminder.py", prompt, root)["hookSpecificOutput"]["additionalContext"]
            self.assertEqual(text.split("\n")[1:], ["Lessons that may apply to this prompt (agent-steddy lessons find; read the whole entry in the lessons file before you lean on one):",
                                                     "- clear-the-cache (seen 1 time): clear the cache in CI", "  when: a CI build fails after a dependency changed"])
            self.assertEqual(run_hook("gate_reminder.py", self.PROMPT, root)["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)  # one shared term is not enough
            write_config(root, {**GUIDED, "reminder": {"enabled": False}})
            self.assertEqual(run_hook("gate_reminder.py", prompt, root)["hookSpecificOutput"]["additionalContext"].split("\n")[0][:30], "Lessons that may apply to this")
            write_config(root, {**GUIDED, "reminder": {"enabled": False}, "recall": {"prompt": False}})
            self.assertIsNone(run_hook("gate_reminder.py", prompt, root))
            notification = {"hook_event_name": "UserPromptSubmit", "prompt": "<task-notification>the CI build fails again</task-notification>"}
            write_config(root, GUIDED)
            self.assertNotIn("Lessons that may apply", run_hook("gate_reminder.py", notification, root)["hookSpecificOutput"]["additionalContext"])

    def test_a_project_outside_a_repo_gets_the_reminder_and_no_clock_and_with_the_defaults_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(run_hook("gate_reminder.py", self.PROMPT, tmp, env={"CLAUDE_PLUGIN_DATA": ""}))  # no state and no git: the meter knows nothing
            write_config(tmp, GUIDED)
            out = run_hook("gate_reminder.py", self.PROMPT, tmp, env={"CLAUDE_PLUGIN_DATA": ""})
            self.assertEqual(out["hookSpecificOutput"]["additionalContext"], project_config.DEFAULT_REMINDER)
            self.assertEqual(os.listdir(tmp), [".claude"])

    def test_it_fails_open_with_a_broken_config_or_no_input(self):
        with repo() as root:
            for config in [["not", "an", "object"], {"reminder": 3}, {"meter": "on"}]:
                write_config(root, config)
                text = run_hook("gate_reminder.py", self.PROMPT, root)["hookSpecificOutput"]["additionalContext"]
                self.assertTrue(text.startswith(METER) and "\n" not in text, (config, text))  # the defaults: the meter line alone
            for raw in ["", "not json"]:
                self.assertIn("hookSpecificOutput", run_hook("gate_reminder.py", None, root, raw=raw))  # the input is not needed
                self.assertTrue(pending(root)["task"].startswith("auto 20"), raw)  # an unreadable input is a prompt, so the clock still starts



class Order(unittest.TestCase):
    """What the prompt hook prints with the defaults and with each part turned on, in which order."""

    PROMPT = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "the CI build fails again"}
    METER_LINE = METER + "task auto 0 min | bash this session: 0 runs, 0 failed | branch main, 0 uncommitted files"

    def with_lessons(self, root):
        """A rule seen twice and not promoted, whose When line matches PROMPT."""
        (root / "docs/agents").mkdir(parents=True)
        entry = "## 2026-10-0{day} - t{day} - roles: web\n- Rule [clear-the-cache]: clear the cache in CI\n  - When: a CI build fails after a dependency changed\n\n"
        (root / "docs/agents/lessons.md").write_text(entry.format(day=1) + entry.format(day=2))

    def lines(self, root, **extra):
        out = run_hook("gate_reminder.py", {**self.PROMPT, **extra}, root)
        return out["hookSpecificOutput"]["additionalContext"].split("\n") if out else None

    def test_the_defaults_print_the_meter_line_alone_even_when_a_rule_matches_the_prompt(self):
        with repo() as root:
            self.assertEqual(self.lines(root), [self.METER_LINE])
            self.with_lessons(root)
            lines = self.lines(root)
            self.assertEqual(lines[0], self.METER_LINE.replace("0 uncommitted files", "1 uncommitted file"))  # docs/ is new in the tree
            self.assertEqual(lines[1:], [LINE.format(n=1, keys="clear-the-cache")])  # the learning loop line, and no recalled lesson: recall.prompt is off

    def test_with_everything_on_the_order_is_reminder_meter_learning_loop_then_lessons(self):
        with repo() as root:
            self.with_lessons(root)
            write_config(root, {"reminder": {"enabled": True}, "recall": {"prompt": True}})
            lines = self.lines(root)
            self.assertEqual(lines[0], project_config.DEFAULT_REMINDER)
            self.assertTrue(lines[1].startswith(METER), lines[1])
            self.assertEqual(lines[2], LINE.format(n=1, keys="clear-the-cache"))
            self.assertTrue(lines[3].startswith("Lessons that may apply to this prompt"), lines[3])
            self.assertEqual(len(lines), 6)
            self.assertEqual(sum(line.startswith("Learning loop") for line in lines), 1)

    def test_each_part_leaves_out_only_itself(self):
        with repo() as root:
            self.with_lessons(root)
            write_config(root, {"meter": {"enabled": False}, "recall": {"prompt": True}})
            lines = self.lines(root)  # recall alone: no meter, and no reminder, so no learning loop line either
            self.assertEqual([line[:20] for line in lines[:1]], ["Lessons that may app"])
            self.assertFalse(any(line.startswith((METER, "Learning loop")) for line in lines))
            write_config(root, {"meter": {"enabled": False}, "reminder": {"enabled": True}})
            self.assertEqual(self.lines(root), [project_config.DEFAULT_REMINDER, LINE.format(n=1, keys="clear-the-cache")])
            write_config(root, {"meter": {"enabled": False}})
            self.assertIsNone(self.lines(root))  # nothing is on: nothing is printed

    def test_the_clock_starts_as_before_and_a_named_task_shows_in_the_meter(self):
        with repo() as root:
            self.lines(root)
            self.assertTrue(pending(root)["task"].startswith("auto 20"))
            start = (dt.datetime.now() - dt.timedelta(minutes=7, seconds=5)).isoformat(timespec="seconds")
            put_pending(root, "pricing page", start)
            self.assertTrue(self.lines(root)[0].startswith(METER + "task pricing page 7 min | "))
            self.assertEqual(pending(root), {"task": "pricing page", "start": start})  # a pending task is never replaced

    def test_a_task_notification_gets_the_meter_and_starts_no_clock(self):
        with repo() as root:
            lines = self.lines(root, prompt="<task-notification>done</task-notification>")
            self.assertEqual(lines, [METER + "bash this session: 0 runs, 0 failed | branch main, 0 uncommitted files"])
            self.assertFalse(pending_file(root).exists())

if __name__ == "__main__":
    unittest.main()

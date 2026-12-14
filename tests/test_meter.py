import contextlib
import datetime as dt
import json
import os
import pathlib
import re
import stat
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import local_state  # noqa: E402
import meter  # noqa: E402
import project_config  # noqa: E402
import tool_timing  # noqa: E402
from hook_runner import git, make_repo, run_hook, write_config  # noqa: E402

NOW = dt.datetime(2026, 12, 14, 12, 0, 0)
PREFIX = "agent-steddy meter: "
VERIFY = "make verify"


@contextlib.contextmanager
def repo():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp).resolve()
        make_repo(root)
        yield root


def state(root):
    folder = local_state.state_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def put_pending(root, task, minutes):
    (state(root) / local_state.PENDING).write_text(json.dumps({"task": task, "start": (NOW - dt.timedelta(minutes=minutes, seconds=30)).isoformat(timespec="seconds")}))


def row(cmd="make test", status="ok", session="s1", agent_id=None, ended_minutes_ago=3, ms=1000):
    """One line of the tool timing log, as tool_timing.handle writes it; it ended `ended_minutes_ago` minutes before NOW."""
    start = NOW - dt.timedelta(minutes=ended_minutes_ago, milliseconds=ms)
    found = {"ts": start.strftime("%Y-%m-%dT%H:%M:%S"), "agent": "main" if not agent_id else "acme-web", "ms": ms, "status": status, "cmd": cmd, "session_id": session}
    return {**found, **({"agent_id": agent_id} if agent_id else {})}


def put_rows(root, *rows):
    (state(root) / local_state.TIMES).write_text("".join(json.dumps(item) + "\n" for item in rows))


def line(root, config=None, session="s1"):
    return meter.line(root, {**project_config.DEFAULTS, **(config or {})}, session, NOW)


class Parts(unittest.TestCase):
    def test_every_part_is_there_when_everything_is_known(self):
        with repo() as root:
            put_pending(root, "auto 2026-12-14T11:00:00", 12)
            put_rows(root, row(), row(status="fail"), row(cmd=VERIFY, ended_minutes_ago=5))
            (root / "a.txt").write_text("x")
            self.assertEqual(line(root, {"verifyCommand": VERIFY}),
                             f"{PREFIX}task auto 12 min | bash this session: 3 runs, 1 failed | verify: last run 5 min ago, passed | branch main, 1 uncommitted file")

    def test_the_line_states_facts_and_holds_no_imperative_word(self):
        with repo() as root:
            put_pending(root, "pricing page", 3)
            put_rows(root, row(status="fail"))
            text = line(root, {"verifyCommand": VERIFY})
            self.assertIsNone(re.search(r"\b(?:must|should|stop|never|always|please|do not|don't|need)\b", text.lower()), text)
            self.assertTrue(text.startswith(PREFIX) and "\n" not in text, text)

    def test_the_task_part_names_a_named_task_and_says_auto_for_an_auto_task(self):
        with repo() as root:
            put_pending(root, "pricing page", 41)
            self.assertIn(f"{PREFIX}task pricing page 41 min | ", line(root))
            put_pending(root, "auto 2026-12-14T11:19:00", 41)
            self.assertIn(f"{PREFIX}task auto 41 min | ", line(root))
            put_pending(root, "two\nlines   and a very long name " * 5, 1)
            first = line(root).split(" | ")[0]
            self.assertTrue(first.startswith(PREFIX + "task two lines and a very long name two") and first.endswith(" 1 min") and "\n" not in first, first)

    def test_the_task_part_is_left_out_with_no_clock_a_bad_start_or_a_start_in_the_future(self):
        with repo() as root:
            self.assertTrue(line(root).startswith(f"{PREFIX}bash this session: 0 runs, 0 failed | branch main"), line(root))
            for pending in ['{"task": "x"}', '{"task": "x", "start": "not a time"}', '{"task": "x", "start": 7}', "[1]", "{not json"]:
                (state(root) / local_state.PENDING).write_text(pending)
                self.assertNotIn("task", line(root), pending)
            (state(root) / local_state.PENDING).write_text(json.dumps({"task": "x", "start": (NOW + dt.timedelta(minutes=9)).isoformat()}))
            self.assertIn("task x 0 min", line(root))

    def test_the_bash_part_counts_this_session_and_its_main_agent_only(self):
        with repo() as root:
            put_rows(root, row(), row(status="fail"), row(session="s2"), row(agent_id="a1", status="fail"), row(status="ok"), {"ts": "2026-12-14T10:00:00", "ms": 5, "status": "fail", "cmd": "old"})
            self.assertIn("bash this session: 3 runs, 1 failed", line(root))
            self.assertIn("bash this session: 1 run, 0 failed", line(root, session="s2"))
            self.assertIn("bash this session: 0 runs, 0 failed", line(root, session="s3"))

    def test_the_bash_and_verify_parts_need_a_session_id_and_a_readable_log(self):
        with repo() as root:
            put_rows(root, row())
            for session in (None, ""):
                text = line(root, {"verifyCommand": VERIFY}, session=session)
                self.assertNotIn("bash this session", text)
                self.assertNotIn("verify", text)
                self.assertIn("branch main", text)
            self.assertIn("bash this session: 0 runs", line(root, session="other"))
            (state(root) / local_state.TIMES).unlink()
            self.assertIn("bash this session: 0 runs, 0 failed", line(root))  # no log yet: nothing was logged
            (state(root) / local_state.TIMES).mkdir()  # a folder where the log should be: unreadable
            self.assertNotIn("bash this session", line(root))

    def test_a_log_with_broken_lines_is_read_as_far_as_it_goes(self):
        with repo() as root:
            (state(root) / local_state.TIMES).write_text("not json\n" + json.dumps(row()) + "\n[1]\n{\n" + json.dumps(row(status="fail")) + "\n")
            self.assertIn("bash this session: 2 runs, 1 failed", line(root))


class Verify(unittest.TestCase):
    def config(self, **extra):
        return {"verifyCommand": VERIFY, **extra}

    def test_the_part_is_left_out_when_the_project_has_no_verify_command(self):
        with repo() as root:
            put_rows(root, row(cmd=VERIFY))
            for command in (None, "", "  ", 5, ["make", "verify"]):
                self.assertNotIn("verify", line(root, {"verifyCommand": command}), command)

    def test_passed_failed_and_not_run(self):
        with repo() as root:
            self.assertIn("verify: not run in this session", line(root, self.config()))
            put_rows(root, row(cmd=VERIFY, ended_minutes_ago=30))
            self.assertIn("verify: last run 30 min ago, passed", line(root, self.config()))
            put_rows(root, row(cmd=VERIFY, ended_minutes_ago=30), row(cmd=VERIFY, status="fail", ended_minutes_ago=2))
            self.assertIn("verify: last run 2 min ago, failed", line(root, self.config()))
            put_rows(root, row(cmd=VERIFY, status="fail", ended_minutes_ago=30), row(cmd=VERIFY, ended_minutes_ago=0))
            self.assertIn("verify: last run 0 min ago, passed", line(root, self.config()))

    def test_only_a_row_of_this_session_that_equals_the_command_counts(self):
        with repo() as root:
            put_rows(root, row(cmd=VERIFY, session="s2"), row(cmd="make verify --full"), row(cmd="make"), row(cmd="echo make verify"))
            self.assertIn("verify: not run in this session", line(root, self.config()))
            put_rows(root, row(cmd=VERIFY, agent_id="a1", ended_minutes_ago=4))  # a verifier subagent's run of the session counts
            self.assertIn("verify: last run 4 min ago, passed", line(root, self.config()))

    def test_the_command_is_compared_as_the_log_stores_it(self):
        with repo() as root:
            command = f"cd {root} && python3 -m unittest discover -s tests -p 'test_*.py' > {root}/out.txt  # token sbp_" + "a1B2" * 10
            stored = tool_timing.logged_command(command, [str(root), str(root)])
            self.assertNotIn(str(root), stored)
            self.assertNotIn("a1B2", stored)
            put_rows(root, row(cmd=stored, ended_minutes_ago=6))
            self.assertIn("verify: last run 6 min ago, passed", line(root, self.config(verifyCommand=command)))

    def test_a_row_with_no_usable_time_is_not_a_run(self):
        with repo() as root:
            put_rows(root, {**row(cmd=VERIFY), "ts": "yesterday"}, {**row(cmd=VERIFY), "ms": "slow"}, {**row(cmd=VERIFY), "ms": None})
            self.assertIn("verify: not run in this session", line(root, self.config()))


class Branch(unittest.TestCase):
    def test_the_branch_and_the_count_of_uncommitted_files(self):
        with repo() as root:
            self.assertIn("branch main, 0 uncommitted files", line(root))
            (root / "a.txt").write_text("a")
            (root / "dir").mkdir()
            (root / "dir" / "b.txt").write_text("b")
            self.assertIn("branch main, 2 uncommitted files", line(root))  # an untracked folder counts once
            git(root, "add", "a.txt")
            git(root, "commit", "-q", "-m", "a")
            (root / "a.txt").write_text("changed")
            self.assertIn("branch main, 2 uncommitted files", line(root))
            git(root, "switch", "-q", "-c", "feat/x")
            self.assertIn("branch feat/x, 2 uncommitted files", line(root))
            git(root, "checkout", "-q", "--detach")
            self.assertIn("branch (detached), 2 uncommitted files", line(root))

    def test_a_branch_with_an_upstream_shows_its_own_name_only(self):
        with repo() as root, tempfile.TemporaryDirectory() as other:
            git(root, "clone", "-q", ".", other + "/clone")
            self.assertIn("branch main, 0 uncommitted files", line(pathlib.Path(other).resolve() / "clone"))

    def test_a_repo_with_no_commit_has_a_branch_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q", "-b", "trunk")
            self.assertEqual(line(pathlib.Path(tmp).resolve()), f"{PREFIX}bash this session: 0 runs, 0 failed | branch trunk, 0 uncommitted files")

    def test_outside_a_git_repo_there_is_no_branch_part_and_with_nothing_else_no_line(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {"CLAUDE_PLUGIN_DATA": ""}):
            self.assertEqual(line(pathlib.Path(tmp).resolve()), "")

    def test_outside_a_git_repo_the_state_under_the_plugin_data_still_gives_the_other_parts(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as data, mock.patch.dict("os.environ", {"CLAUDE_PLUGIN_DATA": data}):
            root = pathlib.Path(tmp).resolve()
            put_pending(root, "x", 4)
            put_rows(root, row())
            self.assertEqual(line(root), f"{PREFIX}task x 4 min | bash this session: 1 run, 0 failed")

    def test_a_slow_git_leaves_the_part_out_within_the_limit(self):
        with repo() as root, tempfile.TemporaryDirectory() as fake:
            slow = pathlib.Path(fake) / "git"
            slow.write_text("#!/bin/sh\nexec sleep 5\n")
            slow.chmod(slow.stat().st_mode | stat.S_IXUSR)
            put_rows(root, row())
            with mock.patch.object(meter, "GIT_SECONDS", 0.3), mock.patch.dict(os.environ, {"PATH": fake + os.pathsep + os.environ["PATH"]}):
                started = time.monotonic()
                text = line(root)
                self.assertLess(time.monotonic() - started, 3)
            self.assertNotIn("branch", text)
            self.assertIn("bash this session: 1 run, 0 failed", text)  # the other parts are still there

    def test_a_part_that_raises_leaves_out_only_itself(self):
        with repo() as root:
            put_rows(root, row())
            with mock.patch.object(meter, "bash_part", side_effect=RuntimeError("boom")):
                text = line(root)
            self.assertNotIn("bash this session", text)
            self.assertIn("branch main", text)


def entry(kind="assistant", sidechain=False, usage=None, text="SECRET-CONTENT"):
    """One line of a Claude Code transcript, with the fields the meter reads and a message text that must never come out."""
    message = {"role": kind, "content": [{"type": "text", "text": text}]}
    if usage is not None:
        message["usage"] = usage
    return {"type": kind, "isSidechain": sidechain, "message": message, "uuid": "u"}


def usage(input_tokens=2, read=0, created=0, output=500):
    return {"input_tokens": input_tokens, "cache_read_input_tokens": read, "cache_creation_input_tokens": created, "output_tokens": output, "service_tier": "standard"}


def transcript(folder, *rows, raw=b""):
    path = pathlib.Path(folder) / "transcript.jsonl"
    path.write_bytes(b"".join(json.dumps(item).encode() + b"\n" for item in rows) + raw)
    return str(path)


class Context(unittest.TestCase):
    """The context part, from a fixture shaped like a real transcript (checked 2026-12-14 on one: type, isSidechain, message.usage)."""

    def part(self, *rows, raw=b""):
        with tempfile.TemporaryDirectory() as folder:
            return meter.context_part(transcript(folder, *rows, raw=raw))

    def test_the_context_is_the_input_and_both_cache_counts_of_the_newest_main_thread_entry_in_thousands(self):
        older = entry(usage=usage(2, 100_000, 5_000))
        newest = entry(usage=usage(2, 173_581, 3_598, output=504))
        self.assertEqual(self.part(entry("user"), older, entry("user"), newest, entry("user")), "context 177k tokens")
        self.assertEqual(self.part(older), "context 105k tokens")
        self.assertEqual(self.part(entry(usage=usage(2, 0, 0))), "context 1k tokens")  # a small context is still shown
        self.assertEqual(self.part(entry(usage=usage(1_000_000, 0, 0))), "context 1000k tokens")

    def test_the_window_of_the_hook_input_is_shown_after_the_size_and_a_bad_window_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = transcript(folder, entry(usage=usage(2, 47_000, 1_000)))
            self.assertEqual(meter.context_part(path, 1_000_000), "context 48k / 1000k tokens")
            self.assertEqual(meter.context_part(path, 200_000), "context 48k / 200k tokens")
            self.assertEqual(meter.context_part(path), "context 48k tokens")
            self.assertEqual(meter.context_part(path, None), "context 48k tokens")
            self.assertIsNone(meter.context_part(str(pathlib.Path(folder) / "missing.jsonl"), 1_000_000))  # no number, no part, whatever the window
        for data, window in [({"context_window": {"context_window_size": 1_000_000}}, 1_000_000), ({"context_window": {"context_window_size": 200000, "x": 1}}, 200_000),
                             ({}, None), (None, None), ([], None), ({"context_window": None}, None), ({"context_window": {}}, None), ({"context_window": []}, None),
                             ({"context_window": {"context_window_size": 0}}, None), ({"context_window": {"context_window_size": -5}}, None),
                             ({"context_window": {"context_window_size": True}}, None), ({"context_window": {"context_window_size": "1000000"}}, None),
                             ({"context_window": {"context_window_size": 1e6}}, None)]:
            self.assertEqual(meter.window_of(data), window, data)

    def test_the_line_carries_the_window_in_its_first_part(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            path = transcript(folder, entry(usage=usage(2, 173_581, 3_598)))
            text = meter.line(root, project_config.DEFAULTS, "s1", NOW, path, 1_000_000)
            self.assertTrue(text.startswith(PREFIX + "context 177k / 1000k tokens | "), text)
            self.assertTrue(meter.line(root, project_config.DEFAULTS, "s1", NOW, path).startswith(PREFIX + "context 177k tokens | "))

    def test_a_sidechain_entry_and_an_entry_with_no_tokens_are_skipped(self):
        main = entry(usage=usage(2, 60_000, 4_000))
        self.assertEqual(self.part(main, entry(sidechain=True, usage=usage(2, 190_000, 0))), "context 64k tokens")
        self.assertEqual(self.part(main, entry(usage=usage(0, 0, 0, output=0))), "context 64k tokens")  # a synthetic entry carries zeros
        self.assertIsNone(self.part(entry(sidechain=True, usage=usage(2, 190_000, 0)), entry(usage=usage(0, 0, 0))))

    def test_entries_that_are_not_assistant_entries_with_a_usage_are_left_alone(self):
        self.assertIsNone(self.part())
        self.assertIsNone(self.part(entry("user", usage=usage(2, 9_999)), {"type": "system"}, {"type": "assistant"}, entry()))
        for bad in [{"input_tokens": "9"}, {"input_tokens": True}, {"input_tokens": -5}, {"input_tokens": 2, "cache_read_input_tokens": None}, [1, 2], "x"]:
            self.assertIsNone(self.part(entry(usage=bad)), bad)
        self.assertEqual(self.part(entry(usage={"input_tokens": 12_000})), "context 12k tokens")  # a cache count that is not there counts as 0

    def test_a_missing_unreadable_or_cut_transcript_gives_no_part(self):
        with tempfile.TemporaryDirectory() as folder:
            for path in (None, "", 5, ["x"], str(pathlib.Path(folder) / "missing.jsonl"), folder):
                self.assertIsNone(meter.context_part(path), path)
        self.assertIsNone(self.part(raw=b'{"type": "assistant", "message": {"usage": {"input_tok'))
        self.assertEqual(self.part(entry(usage=usage(2, 9_000)), raw=b"not json \xff\xfe usage assistant\n"), "context 9k tokens")

    def test_only_the_tail_is_read_and_a_huge_line_is_not_parsed(self):
        old = entry(usage=usage(2, 50_000))
        padding = entry("user", text="x" * 4096)
        rows = [old] + [padding] * (meter.CONTEXT_TAIL // 4000 + 10)
        self.assertIsNone(self.part(*rows))  # the only usage lies before the tail
        self.assertEqual(self.part(*rows, entry(usage=usage(2, 70_000))), "context 70k tokens")
        huge = entry("user", text="y" * (3 * meter.CONTEXT_TAIL))
        self.assertIsNone(self.part(old, huge, entry("user")))  # a line longer than the tail is cut, and nothing before it is read
        self.assertIsNone(self.part(old, entry(usage=usage(2, 70_000)), huge))

    def test_no_message_content_comes_out(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            path = transcript(folder, entry(usage=usage(2, 8_000), text="password hunter2"))
            text = meter.line(root, project_config.DEFAULTS, "s1", NOW, path)
            self.assertTrue(text.startswith(PREFIX + "context 8k tokens | "), text)
            self.assertNotIn("hunter2", text)

    def test_the_context_is_the_first_part_and_the_hook_passes_the_path_of_its_input(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            path = transcript(folder, entry("user"), entry(usage=usage(2, 173_581, 3_598)), entry("user"))
            data = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "go on", "transcript_path": path}
            out = run_hook("gate_reminder.py", data, root)["hookSpecificOutput"]["additionalContext"]
            self.assertRegex(out, r"^agent-steddy meter: context 177k tokens \| task auto 0 min \| bash this session: 0 runs, 0 failed \| branch main, 0 uncommitted files$")
            data["transcript_path"] = str(pathlib.Path(folder) / "missing.jsonl")
            self.assertTrue(run_hook("gate_reminder.py", data, root)["hookSpecificOutput"]["additionalContext"].startswith(PREFIX + "task auto"))
            del data["transcript_path"]
            self.assertTrue(run_hook("gate_reminder.py", data, root)["hookSpecificOutput"]["additionalContext"].startswith(PREFIX + "task auto"))

    def test_the_prompt_hook_shows_the_window_when_its_input_gives_one(self):
        with tempfile.TemporaryDirectory() as folder, repo() as root:
            path = transcript(folder, entry(usage=usage(2, 47_000, 1_000)))
            data = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "go on", "transcript_path": path}
            shown = run_hook("gate_reminder.py", {**data, "context_window": {"context_window_size": 1_000_000}}, root)["hookSpecificOutput"]["additionalContext"]
            self.assertTrue(shown.startswith(PREFIX + "context 48k / 1000k tokens | task auto"), shown)
            for window in ({}, {"context_window_size": "big"}, None):
                self.assertTrue(run_hook("gate_reminder.py", {**data, "context_window": window}, root)["hookSpecificOutput"]["additionalContext"].startswith(PREFIX + "context 48k tokens | "), window)
            self.assertTrue((local_state.state_dir(root) / local_state.PENDING).is_file())  # the clock started all the same


class Cost(unittest.TestCase):
    def test_a_log_of_five_thousand_rows_costs_well_under_a_second(self):
        with repo() as root:
            (state(root) / local_state.TIMES).write_text("".join(json.dumps(row(cmd=f"make test {number}", status="fail" if number % 7 == 0 else "ok", session=f"s{number % 3}")) + "\n" for number in range(5000)))
            put_pending(root, "auto 2026-12-14T11:00:00", 5)
            started = time.perf_counter()
            text = line(root, {"verifyCommand": VERIFY}, session="s1")
            took = time.perf_counter() - started
            self.assertIn("bash this session: ", text)
            self.assertLess(took, 1.0, f"{took:.3f} s")

    def test_only_the_tail_of_the_log_is_read(self):
        with repo() as root:
            old = "".join(json.dumps(row(status="fail")) + "\n" for _ in range(3000))  # many more bytes than the tail
            new = "".join(json.dumps(row()) + "\n" for _ in range(4))
            (state(root) / local_state.TIMES).write_text(old + new)
            self.assertGreater(len(old), tool_timing.TAIL)
            count, failed = [int(word) for word in line(root).split("bash this session: ")[1].split(" | ")[0].replace(",", "").split() if word.isdigit()]
            self.assertLess(count, 3004)  # the rows before the tail are not counted
            self.assertEqual(count - failed, 4)


class Hook(unittest.TestCase):
    """The prompt hook as Claude Code runs it: the session id of the input picks the rows."""

    def test_the_session_id_of_the_hook_input_picks_the_rows(self):
        with repo() as root:
            write_config(root, {"verifyCommand": VERIFY})
            put_rows(root, row(), row(cmd=VERIFY, status="fail", ended_minutes_ago=0), row(session="s2"))
            data = {"hook_event_name": "UserPromptSubmit", "prompt": "go on"}
            first = run_hook("gate_reminder.py", {**data, "session_id": "s1"}, root)["hookSpecificOutput"]["additionalContext"]
            self.assertRegex(first, r"^agent-steddy meter: task auto 0 min \| bash this session: 2 runs, 1 failed \| verify: last run \d+ min ago, failed \| branch main, 1 uncommitted file$")  # the config file is the one
            second = run_hook("gate_reminder.py", {**data, "session_id": "s2"}, root)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("bash this session: 1 run, 0 failed | verify: not run in this session", second)
            none = run_hook("gate_reminder.py", data, root)["hookSpecificOutput"]["additionalContext"]  # no session id: unknown, so left out
            self.assertNotIn("bash this session", none)
            self.assertNotIn("verify", none)


if __name__ == "__main__":
    unittest.main()

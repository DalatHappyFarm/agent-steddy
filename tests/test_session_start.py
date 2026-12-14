import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import resume  # noqa: E402
import session_start  # noqa: E402
from hook_runner import git, make_repo, run_hook, write_config  # noqa: E402

POINTER = "Resume note for feat/x from 2026-10-30 14:05: run agent-steddy resume before you start."


def hook(root, source="startup"):
    out = run_hook("session_start.py", {"hook_event_name": "SessionStart", "source": source}, root)
    return out["hookSpecificOutput"]["additionalContext"] if out else None


def repo(tmp):
    root = pathlib.Path(tmp).resolve()
    make_repo(root)
    return root


def pause(root):
    git(root, "switch", "-q", "-c", "feat/x")
    resume.pause(root, {}, intent="i", done="d", next_step="n", now=dt.datetime(2026, 10, 30, 14, 5))


class Text(unittest.TestCase):
    def test_the_description_is_short_descriptive_and_a_fact_in_each_sentence(self):
        text = session_start.description({"verifyCommand": "make verify"})
        self.assertLess(len(text.split()), 70)
        for sentence in re.split(r"(?<=\.) ", text):
            self.assertLessEqual(len(sentence.split()), 25, sentence)
        for word in ("must", "should", "never", "always", "do not", "need to", "you "):
            self.assertNotIn(word, text.lower(), word)
        # Claude Code lists the skills and CLAUDE.md carries the walls, so the text names neither
        for word in ("gates", "skill", "walls"):
            self.assertNotIn(word, text.lower(), word)

    def test_the_description_names_the_hooks_the_meter_line_and_its_parts(self):
        self.assertIn("hooks deny or ask about some commands, and say why", session_start.DESCRIPTION)
        self.assertIn("Each prompt, and each turn that used tools, brings an `agent-steddy meter:` line.", session_start.DESCRIPTION)
        for part in ("context size", "task time", "Bash runs and failures", "last verify result", "branch", "uncommitted files"):
            self.assertIn(part, session_start.DESCRIPTION)

    def test_the_finish_sentence_names_the_verify_command_and_comes_only_with_one(self):
        self.assertEqual(session_start.description({}), session_start.DESCRIPTION)
        for command in (None, "", "  ", 5, ["make"]):
            self.assertEqual(session_start.description({"verifyCommand": command}), session_start.DESCRIPTION, command)
        self.assertEqual(session_start.description({"verifyCommand": "make verify"}),
                         session_start.DESCRIPTION + " `agent-steddy record finish <branch>` runs `make verify` and merges the branch without pushing.")
        long = session_start.description({"verifyCommand": "word " * 60})
        self.assertTrue(long.endswith("...` and merges the branch without pushing."), long)
        self.assertNotIn("\n", session_start.description({"verifyCommand": "make\nverify"}))


class Hook(unittest.TestCase):
    def test_with_the_meter_on_every_source_gets_the_description_and_nothing_else_without_a_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            for source in ["startup", "resume", "clear", "compact", "fork"]:
                self.assertEqual(hook(root, source), session_start.DESCRIPTION, source)
            write_config(root, {"verifyCommand": "make verify"})
            self.assertIn("`agent-steddy record finish <branch>` runs `make verify`", hook(root))

    def test_the_resume_pointer_comes_first_and_the_description_follows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            pause(root)
            for source in ["startup", "compact"]:
                self.assertEqual(hook(root, source), f"{POINTER}\n{session_start.DESCRIPTION}", source)

    def test_with_the_meter_off_there_is_no_description_and_the_pointer_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            write_config(root, {"meter": {"enabled": False}})
            self.assertIsNone(hook(root))
            pause(root)
            self.assertEqual(hook(root), POINTER)

    def test_a_broken_config_gives_the_defaults_and_nothing_on_stderr_and_a_folder_that_is_not_a_repo_still_gets_the_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / ".claude").mkdir()
            (root / ".claude" / "agent-steddy.json").write_text("{ broken")
            done = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "session_start.py")], input="{}", capture_output=True, text=True, env={"CLAUDE_PROJECT_DIR": str(root), "PATH": "/usr/bin:/bin"})
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual(json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"], session_start.DESCRIPTION)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(hook(tmp), session_start.DESCRIPTION)  # the description needs no git


if __name__ == "__main__":
    unittest.main()

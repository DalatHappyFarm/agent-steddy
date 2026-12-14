"""Where the kit keeps its local state, and which project a process belongs to, plus the small helpers the commands share (`Refuse`, `git`, `one_line`).

The state is the pending task clock, the tool timing log, the session markers and the resume notes; it is never committed.
It lives in the git common dir (`<repo>/.git/agent-steddy/`), which every worktree of a repo shares.
Outside a git repo it falls back to `CLAUDE_PLUGIN_DATA`, which Claude Code gives to hook processes and not to the commands the Bash tool runs.
"""
import datetime as dt
import hashlib
import json
import os
import subprocess
from pathlib import Path

NAME = "agent-steddy"
PENDING = "pending-task.json"  # the task clock: {"task", "start", "prompt_start"}
TIMES = "tool-times.jsonl"  # one line per Bash command
MARKS = "tool-marks"  # start times of Bash commands that have not finished
SESSIONS = "sessions"  # one marker per Claude Code session whose hooks run (session_marker.py)
STALE_AUTO_HOURS = 12


class Refuse(Exception):
    """A command of the `agent-steddy` CLI that will not run; the message says why and the CLI exits with `code`.

    The code is 1 by default, and 2 for the refusals that ask the caller for another key, target or task name (the learning loop, `metrics log`).
    """

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def git(root, *args, check=True, timeout=None):
    """The finished `git -C root args...`; a failure raises Refuse unless `check` is false, and a call that runs past `timeout` seconds raises subprocess.TimeoutExpired."""
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout)
    if check and done.returncode:
        raise Refuse(f"git {' '.join(args)} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done


def one_line(name, value):
    """`value` stripped; a Refuse when it is empty or has more than one line."""
    value = (value or "").strip()
    if not value:
        raise Refuse(f"{name} is empty")
    if "\n" in value or "\r" in value:
        raise Refuse(f"{name} must be a single line")
    return value


def project_dir():
    """The project root: `CLAUDE_PROJECT_DIR` (set for hooks), else the nearest folder from the cwd up that has `.claude/agent-steddy.json` or `.git`, else the cwd."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    cwd = Path.cwd()
    for folder in [cwd, *cwd.parents]:
        if (folder / ".claude" / "agent-steddy.json").is_file() or (folder / ".git").exists():
            return folder
    return cwd


def git_tree(start):
    """(the root of the working tree that holds `start`, the git common dir of its repo); None outside a repo.

    The root is the first folder from `start` up with a `.git` entry: a folder in a main checkout, a `gitdir:` file in a linked worktree, which names the common dir through the `commondir` file of its own git dir.
    `start` need not exist yet.
    """
    for folder in [start, *start.parents]:
        dot = folder / ".git"
        if dot.is_dir():
            return folder, dot
        if dot.is_file():
            text = dot.read_text(encoding="utf-8")
            if text.startswith("gitdir:"):
                gitdir = folder / text[len("gitdir:"):].strip()  # a relative path starts at the folder, an absolute one replaces it
                commondir = gitdir / "commondir"  # a linked worktree names its common dir here, relative to itself
                return folder, (gitdir / commondir.read_text(encoding="utf-8").strip() if commondir.is_file() else gitdir).resolve()
    return None


def git_common_dir(start):
    """The git common dir of the repo that holds `start`, a linked worktree included; None outside a repo."""
    tree = git_tree(start)
    return tree[1] if tree else None


def state_dir(project):
    """The folder for local state, not created; None outside a git repo when there is no `CLAUDE_PLUGIN_DATA` either."""
    project = Path(project).resolve()
    common = git_common_dir(project)
    if common:
        return common / NAME
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    # one plugin data folder serves every project, so each project outside a repo gets its own subfolder
    return Path(data) / hashlib.sha256(str(project).encode()).hexdigest()[:12] if data else None


def read_pending(state):
    """The pending task clock as a dict; {} when there is none or it cannot be read."""
    try:
        data = json.loads((state / PENDING).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def auto_start(pending, now):
    """The start (a datetime) of an auto task that still counts as the prompt time, else None.

    An auto task is one the prompt hook named `auto <time>` when the owner's prompt came and no task was pending.
    One older than STALE_AUTO_HOURS is a prompt that never reached `metrics log` (a question, a session that ended), not the prompt of the task being logged now.
    """
    start = pending.get("start")
    if not (str(pending.get("task", "")).startswith("auto ") and isinstance(start, str)):
        return None
    try:
        when = dt.datetime.fromisoformat(start)
        return when if now - when <= dt.timedelta(hours=STALE_AUTO_HOURS) else None
    except (ValueError, TypeError):  # not a time, or one with a time zone
        return None

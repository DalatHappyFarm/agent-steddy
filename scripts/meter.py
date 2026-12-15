"""The meter line of the prompt hook and of the turn hook: facts about the task and the session, no instructions.

  agent-steddy meter: context <N>k tokens | task <name or auto> <N> min | bash this session: <n> runs, <f> failed | verify: <last run X min ago, passed|failed | not run in this session> | branch <b>, <k> uncommitted files

Each part is left out when it is unknown, and the whole line is empty when every part is.
- context: the size of the main thread's context, from the hook input's `transcript_path`: the newest assistant entry of the main thread (`isSidechain` is not true) with a `message.usage`,
  input_tokens + cache_read_input_tokens + cache_creation_input_tokens of it, in thousands. An entry with no tokens (a synthetic one) is skipped.
  The model never sees this number itself. Only the last CONTEXT_TAIL bytes of the file are read, and only lines that name a usage are parsed; no message content is read out.
  When the hook input gives `context_window.context_window_size` the part shows the window too: `context <N>k / <W>k tokens`.
  At the prompt, the usage is that of the last turn before it. At `PostToolBatch` (turn_meter.py) the last assistant entry is the turn that has just run, so the number is current.
- task: the pending task clock (local_state.read_pending); the name shows only for a named task, and `auto` stands for the auto task of the prompt hook.
- bash: the Bash commands of this session's MAIN agent, the rows of the tool timing log with the hook input's `session_id` and no `agent_id`.
  A subagent's commands are its own, and counting them would hide the retry loops of the main agent.
- verify: only when `verifyCommand` is set. The newest row (the last in the log) of this session, from any agent, whose command equals the verify command as the log stores commands (tool_timing.logged_command).
  `record finish` runs the verify command itself and not through the Bash tool, so only a run by a Bash call counts; a call with other arguments, such as `--full`, is another command.
- branch: one `git status --porcelain -b` call with a 2 second limit; the count has one entry for each line, so an untracked folder counts once. Outside a git repo the part is left out.
The log is read from its last tool_timing.TAIL bytes, like the premise nudge; a session with more rows than that shows the count of those.
Any error leaves the part out, and the function never raises.
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script directory off the path
import local_state  # noqa: E402
import tool_timing  # noqa: E402

GIT_SECONDS = 2  # the hook's own limit is 5 seconds
NAME_CAP = 60
CONTEXT_TAIL = 1024 * 1024  # a transcript line holds a whole tool result, so this reaches back a few turns
USAGE_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def minutes_since(when, now):
    """Whole minutes from `when` to `now`, 0 when `when` is in the future."""
    return max(0, int((now - when).total_seconds() // 60))


def context_tokens(row):
    """The tokens in the context of an assistant entry of the transcript, 0 when it has no usage (or a malformed one)."""
    message = row.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        return 0
    counts = [usage.get(key, 0) for key in USAGE_KEYS]
    return sum(counts) if all(isinstance(count, int) and not isinstance(count, bool) and count >= 0 for count in counts) else 0


def thousands(count):
    return f"{max(1, round(count / 1000))}k"


def window_of(data):
    """The context window size of a hook input (`context_window.context_window_size`), None when it is not a positive integer."""
    window = data.get("context_window") if isinstance(data, dict) else None
    size = window.get("context_window_size") if isinstance(window, dict) else None
    return size if isinstance(size, int) and not isinstance(size, bool) and size > 0 else None


def context_part(transcript_path, window=None):
    """`context <N>k tokens`, or `context <N>k / <W>k tokens` with a window; None when there is no transcript or no main-thread entry with a usage in the tail of it."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return None
    try:
        with open(transcript_path, "rb") as transcript:
            size = transcript.seek(0, os.SEEK_END)
            transcript.seek(max(0, size - CONTEXT_TAIL))
            tail = transcript.read()
    except OSError:
        return None
    for raw in reversed(tail.split(b"\n")):
        if b'"usage"' not in raw or b'"assistant"' not in raw:  # skip the long lines of tool results without parsing them
            continue
        try:
            row = json.loads(raw)  # the cut first line of the tail fails here
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("type") == "assistant" and row.get("isSidechain") is not True:
            tokens = context_tokens(row)
            if tokens:
                return f"context {thousands(tokens)}{f' / {thousands(window)}' if window else ''} tokens"
    return None


def task_part(state, now):
    """`task <name or auto> <N> min`, None when no task is pending or its start cannot be read."""
    pending = local_state.read_pending(state)
    try:
        start = dt.datetime.fromisoformat(pending["start"])
        name = str(pending.get("task", ""))
        return f"task {'auto' if name.startswith('auto ') or not name.strip() else ' '.join(name.split())[:NAME_CAP]} {minutes_since(start, now)} min"
    except (KeyError, TypeError, ValueError):  # no clock, or a start that is not a naive time
        return None


def session_rows(state, session_id):
    """The rows of this session in the tail of the log, oldest first; None when there is no session id or the log cannot be read, [] when it does not exist yet."""
    if not session_id:
        return None
    try:
        rows = tool_timing.tail_rows(state / local_state.TIMES)
    except FileNotFoundError:
        return []
    except OSError:
        return None
    return [row for row in rows if row.get("session_id") == session_id]


def bash_part(rows):
    main = [row for row in rows if not row.get("agent_id")]
    return f"bash this session: {plural(len(main), 'run')}, {sum(row.get('status') == 'fail' for row in main)} failed"


def ended(row):
    """The time the row's command ended: its start (`ts`) plus its duration; None when the row has no usable time."""
    try:
        return dt.datetime.fromisoformat(row["ts"]) + dt.timedelta(milliseconds=row["ms"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def verify_part(rows, command, project, now):
    """`verify: ...` for a project with a verify command, None without one."""
    if not isinstance(command, str) or not command.strip():
        return None
    wanted = tool_timing.logged_command(command, [str(project), os.getcwd()])
    runs = [(row, ended(row)) for row in rows if row.get("cmd") == wanted]
    runs = [(row, when) for row, when in runs if when]
    if not runs:
        return "verify: not run in this session"
    row, when = runs[-1]  # the log is in the order the commands ended, and `ts` has a resolution of one second
    return f"verify: last run {minutes_since(when, now)} min ago, {'failed' if row.get('status') == 'fail' else 'passed'}"


def branch_part(project):
    """`branch <b>, <k> uncommitted files` from one git call, None outside a git repo or when git is slow or fails."""
    try:
        done = local_state.git(project, "--no-optional-locks", "status", "--porcelain", "-b", check=False, timeout=GIT_SECONDS)
        head, *files = done.stdout.splitlines()
        if done.returncode or not head.startswith("## "):
            return None
    except Exception:
        return None
    name = head[3:].removeprefix("No commits yet on ")
    name = "(detached)" if name.startswith("HEAD (no branch)") else name.split("...")[0]
    return f"branch {name}, {plural(len(files), 'uncommitted file')}"


def line(project, config, session_id, now=None, transcript_path=None, window=None):
    """The meter line, "" when no part is known. `window` is the context window size of the hook input, when it gave one."""
    now = now or dt.datetime.now()
    state = local_state.state_dir(project)
    rows = session_rows(state, session_id) if state is not None else None
    parts = [
        (context_part, transcript_path, window),
        (task_part, state, now) if state is not None else None,
        (bash_part, rows) if rows is not None else None,
        (verify_part, rows, config.get("verifyCommand"), Path(project), now) if rows is not None else None,
        (branch_part, project),
    ]
    found = []
    for part in filter(None, parts):
        try:
            text = part[0](*part[1:])
        except Exception:  # one failing part leaves only itself out
            text = None
        if text:
            found.append(text)
    return f"agent-steddy meter: {' | '.join(found)}" if found else ""

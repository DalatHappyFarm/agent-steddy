"""Hook for SessionStart: tell the agent what the kit does here, and that the checked out branch has a resume note.

Runs for every source (startup, resume, clear, compact and fork); the compact source matters most, because the context was just summarized.
Prints one JSON object whose `additionalContext` holds, in this order:
1. `Resume note for <branch> from <date>: run agent-steddy resume before you start.`, when the branch has a note.
2. The description of the kit (DESCRIPTION, and FINISH when the project has a `verifyCommand`), when `meter.enabled` is on (the default). It states facts and gives no rule.
It prints nothing when both are empty.
It reads the note folder first and calls git only when the folder holds a note, so a project that never pauses pays almost nothing.
The hook never blocks and exits 0 whatever happens; an error, a broken config or a project that is not a git repo prints nothing.
"""
import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script directory off the path
import local_state  # noqa: E402
import project_config  # noqa: E402
import resume  # noqa: E402

DESCRIPTION = (
    "The agent-steddy plugin is active in this project. Its hooks deny or ask about some commands, and say why. "
    "Each prompt, and each turn that used tools, brings an `agent-steddy meter:` line. "
    "It shows the context size, the task time, the Bash runs and failures, the last verify result, the branch and the uncommitted files."
)
FINISH = "`agent-steddy record finish <branch>` runs `{command}` and merges the branch without pushing."
COMMAND_CAP = 100  # a long verify command is cut in the text


def description(config):
    """The text that describes the kit, with the finish sentence when the project has a verify command."""
    command = config.get("verifyCommand")
    if isinstance(command, str) and command.strip():
        shown = " ".join(command.split())
        return f"{DESCRIPTION} {FINISH.format(command=shown if len(shown) <= COMMAND_CAP else shown[:COMMAND_CAP] + '...')}"
    return DESCRIPTION


def main():
    project = local_state.project_dir()
    with contextlib.redirect_stderr(io.StringIO()):  # a broken config is reported by the other hooks, not here
        config = project_config.load(project)
        try:
            parts = [resume.pointer(project, config)]
        except Exception:  # a project that is not a git repo has no note, and still gets the description
            parts = []
    if project_config.get(config, "meter", "enabled"):
        parts.append(description(config))
    text = "\n".join(part for part in parts if part)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

"""Project config for every hook: `<project>/.claude/agent-steddy.json` merged over the defaults.

The kit holds the mechanism, each project holds its own settings; this file is the seam between them.
A missing, unreadable or invalid file gives the defaults, so a hook never fails because of its config.
"""
import copy
import json
import os
import sys
from pathlib import Path

DEFAULT_REMINDER = (
    "Seven gates for this request: 1 Intake (the goal, the scope and the size; ask when it is unclear) -> "
    "2 Recall (the rules, the role notes, and the lessons that fit: `agent-steddy lessons find \"<the goal and the plan>\"`) -> "
    "3 Shape (the role, the split, what done means) -> 4 Act -> "
    "5 Prove (evidence you looked at; re-check what sub-agents report) -> "
    "6 Record (decisions with `agent-steddy record decision`, a retro with `agent-steddy record lesson`, a metrics line with `agent-steddy metrics log`) -> "
    "7 Deliver (an honest report; commit or merge only when asked)."
)

DEFAULTS = {
    "workingBranch": "main",
    "verifyCommand": None,
    "agents": {"allowed": ["*"], "models": {}, "writeFences": {}},
    "guards": {"disable": []},
    "handback": {"agents": [], "required": []},  # a project that wants a status or a retro in a hand-back lists the items; the ports check needs none
    "resources": {"ports": [], "hint": ""},  # TCP ports a checked subagent must have released when it stops: ints, or "a-b" strings for ranges
    "commands": {"deny": [], "askFromSubagent": [], "alwaysAsk": []},
    "resume": {"folder": None},  # None keeps the resume notes in the local state; a project-relative folder keeps them in the repo
    "guided": {"agents": ["*"]},  # agent type patterns whose subagents get the gates when they start (subagent_start.py); the built-in read-only types never do
    "meter": {"enabled": True},  # the prompt hook adds the meter line, and the session start hook the description of the kit
    "reminder": {"enabled": False, "text": DEFAULT_REMINDER},  # `enabled` is for the main session (a guided main session); the text also goes to every guided subagent
    "nudges": {"premise": True},  # the premise nudge of tool_timing.py
    "recall": {"prompt": False},  # on for a guided main session: the prompt hook adds the lessons that match the prompt
    "records": {
        "lessons": "docs/agents/lessons.md",
        "metrics": "docs/agents/metrics.jsonl",
        "decisions": "docs/agents/decisions.md",
        "roles": "docs/agents/roles",
        "walls": "docs/agents/walls.md",
        "evals": "docs/agents/evals",
        "guardCases": "docs/agents/guard-cases.txt",
    },
}


def get(config, section, key):
    """config[section][key] when it has the type of the default, else a copy of the default, so a hook never trips over a wrongly typed value."""
    default = DEFAULTS[section][key]
    value = config.get(section)
    value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, type(default)) else copy.deepcopy(default)


def working_branch(config):
    """The branch agents work on and merge into: `workingBranch`, else the default."""
    branch = config.get("workingBranch")
    return branch if isinstance(branch, str) and branch else DEFAULTS["workingBranch"]


def config_path(project_dir=None):
    """The project's config file, `<project>/.claude/agent-steddy.json`; the project is `project_dir`, else `CLAUDE_PROJECT_DIR`, else the cwd."""
    return Path(project_dir or os.environ.get("CLAUDE_PROJECT_DIR") or ".") / ".claude" / "agent-steddy.json"


def load(project_dir=None):
    """The defaults with the project file's values on top: objects merge one level down, lists and scalars replace."""
    path = config_path(project_dir)
    config = copy.deepcopy(DEFAULTS)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("top level is not an object")
    except FileNotFoundError:
        return config
    except (OSError, ValueError) as error:
        print(f"agent-steddy: ignoring {path}: {error}", file=sys.stderr)
        return config
    for key, value in data.items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    return config

"""Hook for SubagentStart: give a guided subagent the gates before its first prompt.

Reads the hook input as JSON on stdin and prints one JSON object whose `additionalContext` (hook event `SubagentStart`) is `reminder.text` of the project config, the seven gates by default.
This is the method that a weaker model does better with, so a subagent gets it as a frame and the main session does not (its prompt hook gives it the meter).
`reminder.enabled` is the switch of the main session only and has no say here; an empty `reminder.text` adds nothing.
A subagent is guided when its `agent_type` matches a pattern of `guided.agents` (fnmatch, `["*"]` by default) and is not one of the BUILT_IN types that only read.
The text is cut to the 10,000 characters that Claude Code takes as context from one hook.
The hook cannot block a subagent, never blocks, and exits 0 whatever happens.
"""
import fnmatch
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script directory off the path
import project_config  # noqa: E402

BUILT_IN = ("Explore", "Plan", "statusline-setup", "claude-code-guide")  # Claude Code's read-only types: they gain nothing from the gates
LIMIT = 10_000


def context(data, config):
    """The text to give the subagent, None when it is not guided or the project has no text."""
    agent = data.get("agent_type")
    if not isinstance(agent, str) or not agent or agent in BUILT_IN:
        return None
    if not any(fnmatch.fnmatchcase(agent, pattern) for pattern in project_config.get(config, "guided", "agents") if isinstance(pattern, str)):
        return None
    text = project_config.get(config, "reminder", "text").strip()
    return text[:LIMIT] or None


def main():
    text = context(json.load(sys.stdin), project_config.load())
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": text}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

"""Hook for PostToolBatch: give the main agent the meter line after each turn that used tools.

Claude Code fires PostToolBatch once after a model turn whose tool calls all finished: one event for four parallel calls, one for each of four sequential turns.
Its `additionalContext` reaches the model, so the line shows the context size and the other facts of the meter (meter.py) while the agent works, not only at the prompt.
The last assistant entry of the transcript is the turn that has just run, so the context part is current.
When the input has `context_window.context_window_size` the context part shows the window too.
The input of a subagent carries `agent_id` (checked live, Claude Code 2.1.346); the hook prints nothing for it, since the meter is the facts of the main thread.
It prints nothing when `meter.enabled` is off or no part is known.
It does not start or touch the task clock, and it prints no learning loop line or lessons: those stay on the prompt hook.
The hook never blocks and exits 0 whatever happens.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script directory off the path
import local_state  # noqa: E402
import meter  # noqa: E402
import project_config  # noqa: E402


def output(data, project, config):
    """The hook output for this input, None when it has nothing to add."""
    if not isinstance(data, dict) or data.get("agent_id") or not project_config.get(config, "meter", "enabled"):
        return None
    session_id, transcript_path = data.get("session_id"), data.get("transcript_path")
    text = meter.line(project, config, session_id if isinstance(session_id, str) else None,
                      transcript_path=transcript_path if isinstance(transcript_path, str) else None, window=meter.window_of(data))
    return {"hookSpecificOutput": {"hookEventName": "PostToolBatch", "additionalContext": text}} if text else None


def main():
    project = local_state.project_dir()
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        return
    result = output(data, project, project_config.load(project))
    if result:
        print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

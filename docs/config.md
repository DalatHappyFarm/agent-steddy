# Project config

The kit holds the mechanism, each project holds its own settings.
This file is the seam between them: `.claude/agent-steddy.json` in the project root.
Every hook reads it through `scripts/project_config.py`.
A complete example is in [`examples/acme/.claude/agent-steddy.json`](../examples/acme/.claude/agent-steddy.json).

## Loading

The path is `<project_dir>/.claude/agent-steddy.json`.
`project_dir` is the `CLAUDE_PROJECT_DIR` environment variable, then the current directory.
A missing file gives the defaults.
Invalid JSON, or JSON whose top level is not an object, gives the defaults and one line on stderr that names the file.
The file's values override the defaults key by key at the top level and one level down.
Objects merge, lists and scalars replace.
So `{"agents": {"allowed": ["acme-*"]}}` replaces only `agents.allowed` and keeps the other `agents` defaults.
Unknown keys are kept and are not an error.

## Keys

| Key | Default | Read by |
| --- | --- | --- |
| `workingBranch` | `"main"` | `scripts/record.py` |
| `verifyCommand` | `null` | `scripts/record.py` |
| `agents.allowed` | `["*"]` | `scripts/guard_agent.py` |
| `agents.models` | `{}` | `scripts/guard_agent.py` |
| `agents.writeFences` | `{}` | `scripts/guard_write.py` |
| `guards.disable` | `[]` | `scripts/guard_bash.py` |
| `handback.agents` | `[]` | `scripts/stop_check.py` |
| `handback.required` | `[]` | `scripts/stop_check.py` |
| `resources.ports` | `[]` | `scripts/stop_check.py` |
| `resources.hint` | `""` | `scripts/stop_check.py` |
| `commands.deny` | `[]` | `scripts/guard_bash.py` |
| `commands.askFromSubagent` | `[]` | `scripts/guard_bash.py` |
| `commands.alwaysAsk` | `[]` | `scripts/guard_bash.py` |
| `resume.folder` | `null` | `scripts/resume.py`, `scripts/session_start.py`, `scripts/record.py` |
| `guided.agents` | `["*"]` | `scripts/subagent_start.py` |
| `meter.enabled` | `true` | `scripts/gate_reminder.py`, `scripts/meter.py`, `scripts/session_start.py` |
| `reminder.enabled` | `false` | `scripts/gate_reminder.py` |
| `reminder.text` | the seven gates | `scripts/gate_reminder.py`, `scripts/subagent_start.py` |
| `nudges.premise` | `true` | `scripts/tool_timing.py` |
| `recall.prompt` | `false` | `scripts/gate_reminder.py` |
| `records.lessons` | `"docs/agents/lessons.md"` | `scripts/record.py`, `scripts/lessons.py`, `scripts/gate_reminder.py`, `scripts/evals.py` |
| `records.metrics` | `"docs/agents/metrics.jsonl"` | `scripts/metrics.py` |
| `records.decisions` | `"docs/agents/decisions.md"` | `scripts/record.py` |
| `records.roles` | `"docs/agents/roles"` | `scripts/lessons.py` |
| `records.walls` | `"docs/agents/walls.md"` | `scripts/lessons.py`, `scripts/evals.py` |
| `records.evals` | `"docs/agents/evals"` | `scripts/evals.py`, `scripts/cli.py`, `scripts/gate_reminder.py` |
| `records.guardCases` | `"docs/agents/guard-cases.txt"` | `scripts/guard_cases.py`, `scripts/cli.py` |

- `workingBranch` is the branch agents work on and merge into; `record finish` fast-forwards it.
- `verifyCommand` is the command that proves a change, or `null` when the project has none.
  `record finish` runs it through a shell in the project root.
- `agents.allowed` is a list of agent type patterns; only those agent types may be started.
  The default `["*"]` allows every type, and `[]` allows none.
- `agents.models` maps an agent type pattern to the model that agent must run on, for example `"acme-docs": "haiku"`.
  The model name is matched as a substring of the model the call passes, ignoring case, so `haiku` accepts `claude-haiku-4-5`.
- `agents.writeFences` maps an agent type pattern to the list of path prefixes that agent may write, for example `"acme-auditor": ["docs/reviews/"]`.
  An agent type that matches no pattern is not fenced, and an empty list fences an agent out of every write.
  A prefix is relative to the worktree that holds the file, so one entry covers the main checkout and every linked worktree of the repo (see [Write fence](#write-fence)).
- `guards.disable` is a list of built-in rule ids (see [Built-in rules](#built-in-rules)) that this project turns off.
  An id that no rule has is ignored, so a typo leaves the rule on.
- `handback.agents` is a list of agent type patterns whose final message is checked when they stop.
  The default `[]` checks no agent, so a project opts in.
- `handback.required` is a list of `{"id": "<name>", "pattern": "<regular expression>", "hint": "<text>"}` objects: what the final message of a checked agent must contain.
  The default `[]` asks for nothing, so a checked agent is blocked only for a dev port it left listening (see [Ports left listening](#ports-left-listening)).
  A project that wants a status, a verification level or a retro line in each hand-back lists them, for example `{"id": "status", "pattern": "\\b(?:PASS|ISSUES|BLOCKED)\\b", "hint": "a status: PASS, ISSUES or BLOCKED"}`, `{"id": "verification", "pattern": "(?i:verif)|\\bL[0-5]\\b", "hint": "the verification level used"}` and `{"id": "retro", "pattern": "(?i:retro)", "hint": "a one line retro (worked / exposed / rule)"}`.
  The templates end each agent file, and the brief, with a four line block (`Status`, `Verification`, `Resources` and `Retro`) that the agent copies to the top of its final message and fills in; the words of those lines satisfy these three items, so a hand-back that fills the block in passes on the first try, and a project that sets its own list keeps the block in step with it.
  Before 0.8.0 the default was those three items; a project that relied on it lists them now.
  A list in the config replaces the default list.
- `resources.ports` is a list of the TCP ports that must not be listening when a checked subagent stops: an integer such as `5173`, or a string `"a-b"` for a range such as `"5173-5179"`.
  The default `[]` checks nothing.
  It applies to the agent types of `handback.agents`; an entry that is neither a port nor a range is skipped.
- `resources.hint` is what to stop, in a few words, for the message that names the busy ports, for example `"stop the dev server and headless Chrome"`.
  The default `""` adds nothing.
- `commands.deny` is a list of `{"match": "<words>", "reason": "<text>"}` objects; a matching command is always blocked and the agent sees the reason.
  A rule without a `reason` still blocks and says which rule matched.
- `commands.askFromSubagent` is a list of `"<words>"` patterns; a subagent that runs a matching command makes the owner confirm it.
  The main session runs the same command without asking.
  A subagent is a hook input with a non-empty `agent_type`.
- `commands.alwaysAsk` is a list of `"<words>"` patterns; a matching command makes the owner confirm it, whoever runs it.
- `resume.folder` is where the [resume notes](#resume-notes) live: `null` keeps them in the local state, a folder relative to the project root (for example `docs/agents/resume`) keeps them in the repo, where the project can commit them by path so that other machines see them.
  An absolute path, or one with `..`, is refused.
- `guided.agents` is a list of agent type patterns whose subagents get `reminder.text` when they start; the default `["*"]` guides every type but the built-in read-only ones.
  See [Guided subagents](#guided-subagents).
- `meter.enabled` turns the [meter](#meter), on each prompt and after each turn that used tools, and the [session description](#session-description) off when it is `false`; the default is `true`.
- `reminder.enabled` turns the per-prompt reminder of the main session on when it is `true`; the default is `false`, and the task clock starts either way.
  It is the guided main session, see [Gate reminder](#gate-reminder); it does not decide what a subagent gets.
- `reminder.text` is the text of the reminder, and the text that every guided subagent gets; the default lists the seven gates.
  An empty text adds nothing.
- `nudges.premise` turns the [premise nudge](#premise-nudge) off when it is `false`; the command is still logged.
- `recall.prompt` turns on the lessons that the [prompt hook](#gate-reminder) adds when it is `true`; the default is `false`, and `agent-steddy lessons find` works either way.
- `records.*` are paths relative to the project root: the lessons file, the metrics file, the decisions file, the folder of the role cards, the walls file, the folder of the eval cases and the guard cases file.
  The command creates the file and its folder when it first writes to it; the role cards are never created, since `lessons promote` writes into a card that exists (copy `templates/roles/role-card.md` from the plugin).
- `records.roles` is the folder of the role cards, one `<role>.md` for each role; `lessons promote --to <role>` writes into the card of that name, and `lessons check` reads every card of the folder.
- `records.walls` is the project's walls file, the rules that every role reads at gate 2; `lessons promote --to walls` appends to it and creates it when it is missing.
- `records.evals` is the folder of the [lesson evals](#lesson-evals), one Markdown file per case; nothing creates it, a person or an agent writes the cases.
- `records.guardCases` is the text file of [guard cases](#guard-cases), the command lines with the verdict the Bash guard must give each; `agent-steddy guard --cases` reads it, and nothing creates it.

## Decisions

A command gets one of three decisions: allow (the hook prints nothing), ask (the owner confirms in the permission prompt) or deny (the agent sees the reason and the command does not run).
When several rules match, the strictest decision wins and, within it, the first rule in this order:

1. built-in deny rules;
2. `commands.deny`;
3. built-in ask rules, which ask in every session;
4. `commands.alwaysAsk`;
5. `commands.askFromSubagent`, for a subagent only.

So a deny beats an ask, and a built-in rule beats a config rule.
This holds for a whole line: in `make deploy && acme-cli config push` the denied half blocks the line even though the other half only asks.
An ask is not a deny: the owner can approve it.

## Patterns

Agent type patterns are `fnmatch` patterns: `*` matches any run of characters, `?` one character, `[ab]` one of a set.
So `"acme-*"` matches `acme-web` and `acme-docs`.
The keys of `agents.models` and `agents.writeFences` and the items of `handback.agents` are agent type patterns too.
Matching is case-sensitive on every platform.

## Agent guard

`scripts/guard_agent.py` runs before the tool that starts a subagent (`Agent`, and `Task`, its older name).
It checks the call against the project config and denies it with a reason the agent reads, or says nothing to allow it:

1. The call's `subagent_type` must match a pattern of `agents.allowed`.
   A call that names no type is checked as `general-purpose`, the type Claude Code starts then.
2. When the call passes a `model` and a pattern of `agents.models` matches the type, the model must contain that pattern's model name.
   The first matching pattern wins, in the order of the file, so put a specific pattern such as `acme-docs` before a wide one such as `acme-*`.
   A call that passes no `model` is allowed, because the agent file carries its own model.

Everything fails open.
A value of the wrong type is read as the default (`allowed` as a string allows every type), a pattern whose model is not a string allows the call, an entry of the wrong type inside a list is skipped, and any error inside the hook allows the call.

## Write fence

`scripts/guard_write.py` runs before the file-writing tools (`Write`, `Edit`, `MultiEdit` and `NotebookEdit`).
It reads `agent_type` from the hook input and looks for the first pattern of `agents.writeFences`, in the order of the file, that matches it.
A match fences the agent: the file it writes (`file_path`, or `notebook_path` for a notebook) must be one of that pattern's prefixes or sit below one.
Anything else is denied, and the reason lists the allowed prefixes and the refused path.

- A prefix matches whole path parts, so `docs/reviews` allows `docs/reviews/a.md` and not `docs/reviews-old/a.md`.
  A trailing slash makes no difference, and a prefix can also be one file.
- A prefix is relative to the git worktree that holds the file, so one entry such as `cmd/` covers the main checkout and every linked worktree of the repo.
  A worktree can sit inside the project (`.claude/worktrees/<name>/`, where `isolation: worktree` puts it) or beside it (`../acme-worktrees/<name>/`).
  The hook finds the worktree by walking up from the target to the first folder that has a `.git` entry, a folder that may not exist yet when the write creates it, and reads the `.git` files to check that it belongs to the same repository as the project (the same git common dir).
  It runs no git command.
  When the project root is below the repo root, it keeps its place: with the project at `<repo>/app`, the prefix `docs` means `<worktree>/app/docs` in every worktree.
  A prefix is also still read from the project root, so an entry that spells out a worktree, such as `.claude/worktrees/x/cmd/`, keeps working, and a write is allowed when either reading matches.
  A target in another repository, or in none, is judged from the project root only, and the reason names the worktree when the target is in one other than the project root.
- The target is resolved before the check: `..` is applied and symlinks are followed, so a link inside a fenced folder cannot lead out of it.
  A relative target is taken from the hook input's `cwd`, as the tool does, and from the project root when there is none.
- The main session and an agent type that matches no pattern are never fenced.
  The hook input has `agent_type` inside a subagent, and in a main session started with `--agent`, which a fence then covers too.
- The fence guards the file-writing tools only.
  A write through the Bash tool (`echo > file`, `tee`, `sed -i`, a script) is not fenced by this hook, so give a fenced agent no way to write through Bash, or deny those commands with `commands.deny`.

The same fail-open rules as the agent guard apply: a fence that is not a list is ignored, a prefix that is not a string is skipped, and any error inside the hook allows the write.

## Hand-back check

`scripts/stop_check.py` runs when a subagent is about to stop (the `SubagentStop` event).
It reads `agent_type` and `last_assistant_message`, the final text of the agent, from the hook input.
When the agent type matches a pattern of `handback.agents` and the text lacks a `handback.required` item, it blocks the stop: the agent keeps working and reads one line that lists the `hint` of every missing item.
A `hint` falls back to the `id`, then to the `pattern`.

- A `pattern` is a Python regular expression, searched anywhere in the text and case-sensitive.
  A pattern that ignores case starts with `(?i)`, for example `(?i)retro`; inside a pattern, `(?i:...)` limits the flag to a group.
- The check blocks once.
  When the agent stops again after the block, the hook input has `stop_hook_active` set to true and the hook lets it stop, whatever the text says.
  So a hand-back that stays incomplete after one reminder ends the agent anyway; the check cannot trap a session.
- A hook input with no `last_assistant_message` text is not judged, and the agent may stop.
  An empty text lacks every item, so it is blocked.
- An item that is not an object with a string `pattern`, or whose pattern is not a valid regular expression, is skipped.
  A value of the wrong type is read as the default, and any error inside the hook lets the agent stop.

### Ports left listening

The same hook can check that the agent left no dev server behind.
When `resources.ports` lists ports and the agent type matches `handback.agents`, the hook runs `lsof -nP -iTCP:<ports> -sTCP:LISTEN` with a one second limit (the hook limit is 5 seconds).
When something listens, the block names the ports and the `resources.hint`, and asks the agent to release them or to say in its hand-back why they are kept.
One block lists the missing hand-back items and the busy ports together, and it blocks once like the rest, so the agent pays one extra turn at most.

- The block ends with `Only your last message reaches the orchestrator, so end it with your full hand-back again, not just the resource note.`, because an agent that answers a resource block with one line about the port loses its hand-back.
- The probe sees the machine, not the agent's own processes, so a port held by the orchestrator or by another agent counts too; the agent says in its hand-back that the port is not its own.
- Without `lsof`, or when it fails or takes longer than the limit, the probe is skipped and the hand-back check runs alone.

### Guided hand-back

The templates end each agent file, and the brief, with a four line block (`Status`, `Verification`, `Resources` and `Retro`) that the agent copies to the top of its final message and fills in.
The default `handback.required` is empty, so no code checks the words of it; the block is a frame that helps a weaker model.
A project that wants the stop check to hold a guided subagent to the block lists these items; the words of the block satisfy them, so a hand-back that fills it in passes on the first try:

```json
{
  "handback": {
    "agents": ["acme-*"],
    "required": [
      { "id": "status", "pattern": "\\b(?:PASS|ISSUES|BLOCKED)\\b", "hint": "a status: PASS, ISSUES or BLOCKED" },
      { "id": "verification", "pattern": "(?i:verif)|\\bL[0-5]\\b", "hint": "the verification level used" },
      { "id": "retro", "pattern": "(?i:retro)", "hint": "a one line retro (worked / exposed / rule)" }
    ]
  }
}
```

A project that also checks ports adds a fourth item for the resources line: `{ "id": "resources", "pattern": "(?i:resource|released|kept)", "hint": "a resources line (released or kept, and why)" }`.
Before 0.8.0 the first three items were the default, so a project that relied on them lists them now.

## Secret output scan

`scripts/secret_output_scan.py` runs after every Bash command: in `PostToolUse` when the command succeeded and in `PostToolUseFailure` when it failed.
It looks for secrets in the last 200 KB of `stdout` and `stderr`, and in the `error` text of a failed command.
The patterns are in `scripts/secret-patterns.txt`, one per line: a name, a regular expression, and optionally a second expression for placeholders that are not secrets (`password`, `changeme`).
They cover the keys and tokens of common services (Anthropic, OpenAI, Stripe, Slack, Google, npm, GitLab, GitHub, AWS, Sentry and more; the file names every one), Postgres URLs with a password, and private key headers.
The patterns are not configurable yet.

When a pattern matches, the agent gets a note that names the pattern and never the value, and tells it not to repeat the secret and to report it to the owner.

- After a command that succeeded, the hook also replaces each secret span with `[REDACTED:<pattern name>]` in the output Claude reads (`updatedToolOutput`); every other field of the output comes back as received.
- After a failure Claude Code reads `additionalContext` only, so the hook warns and cannot replace the text.
- The command has already run when the hook fires.
  The replacement changes only what the agent sees, and telemetry captures the original output (Claude Code hooks reference).
  A leaked secret still has to be rotated.
- This is a safety net after the fact; the built-in `secret-read` rule is what keeps secret files out of the conversation in the first place.

The same fail-open rule applies: any internal error prints nothing and the output stays as it was.

After a failed command the [tool timing](#tool-timing) hook can add a note too, the [premise nudge](#premise-nudge).
The two hooks run in parallel and each prints its own `additionalContext`, which Claude Code hands to the agent as it is; see the premise nudge for what the hooks reference says.

## Local state

The kit keeps a little state per project, and none of it is committed: the pending task clock, the tool timing log, the session markers and the resume notes.
It lives in the `agent-steddy` folder inside the git common dir, for example `.git/agent-steddy/`, so every worktree of a repo shares it.
The files:

- `pending-task.json` is the task clock, written by the prompt hook and read by `agent-steddy metrics`.
- `tool-times.jsonl` is the tool timing log, one line per Bash command.
- `tool-marks/` holds the start time of each Bash command that has not finished.
- `sessions/` holds one marker per Claude Code session whose hooks run, named by the session id; the [hooks live check](#hooks-live-check) reads it.
- `resume/` holds the [resume notes](#resume-notes), one file per branch, unless `resume.folder` puts them in the project.

Outside a git repo the hooks use a folder per project under `CLAUDE_PLUGIN_DATA`, and with neither they keep no state.
The resume notes are the exception: they live in the git common dir only, so a project that is not a git repo has no resume notes in the local state.
Claude Code gives `CLAUDE_PLUGIN_DATA` to hook processes and not to commands that the Bash tool runs.
So in a project that is not a git repo the hooks can write the state and the `agent-steddy` command cannot find it.

## Tool timing

`scripts/tool_timing.py` times every Bash command.
It runs three times per command: `pre` before it (`PreToolUse`), and `post` after a success (`PostToolUse`) or `fail` after a failure (`PostToolUseFailure`).
`pre` stores the start time under the tool call id, and writes the session's marker when it is missing or differs (the [hooks live check](#hooks-live-check)); `post` and `fail` append one line to `tool-times.jsonl` and delete the mark:

```json
{"ts": "2026-10-29T17:40:02", "agent": "main", "ms": 2500, "status": "ok", "cmd": "make test", "session_id": "abc123"}
```

- `agent` is the agent type from the hook input, and `main` in the main session.
- `session_id` is the session id of the hook input, and `agent_id` is the id of the subagent the command ran in; the main session has no `agent_id`, so its lines have none.
  A line written before these fields existed has neither, and `metrics slow` and the nudge read it as before.
- `ms` is the `duration_ms` that Claude Code reports with the result when it does; that leaves out the time the owner took to answer a permission prompt.
  Otherwise it is the time from the mark to the `post` hook.
  A result with neither a duration nor a mark is not logged.
- `cmd` is normalized so that equal work groups together in `agent-steddy metrics slow`.
  A leading `cd <path> &&` is dropped, the project root and the working directory become relative paths, temp paths become `<tmp>`, and heredoc bodies are removed.
  Secrets are replaced by `[REDACTED:<pattern>]` with the patterns of the [secret output scan](#secret-output-scan), and the text is cut to 400 characters after that.
- A command that was denied or interrupted leaves a mark and no line; `metrics slow` deletes marks older than a day.
- The hook never blocks and exits 0 whatever happens, and a marker that cannot be written does not lose the timing mark; it prints nothing except the premise nudge below.

### Premise nudge

A fix cycle is run, edit, run, and a command that keeps failing through it usually means the fixes share a wrong premise.
After the `fail` hook has logged a failure, it counts how many of the latest runs of that command failed in a row, this one included, and from the second one on it adds one line to what the agent reads:

```text
This command failed <n> times in a row in this session (gates skill: attack the premise).
```

- The runs counted are those of the same normalized command (`cd x && make test` and `make test` are one command, as in the log) by the same session and the same agent: the same `session_id` and the same `agent_id`, or none in the main session.
  Other commands between the runs do not matter, and a run of another session or agent is not counted, nor is a line from before these fields existed.
- A success of that command ends the streak, and the count starts again at the next failure.
- The nudge speaks from `PREMISE_FAILS` = 2 failures in a row; the number is that constant of `scripts/tool_timing.py` and is written nowhere else.
- The hook reads only the last `TAIL` bytes of the log (256 KB), so the cost stays small however long the log grows; a run older than that is not seen, and the count can only come out lower.
- The line holds no text of the command, so it can never repeat a secret.
- The nudge counts failures, not premises: whether the fixes share one is the agent's judgment, and the [gates skill](../skills/gates/SKILL.md#rules-inside-the-gates) says what to do when they do.
- `nudges.premise` set to `false` turns it off; the command is still logged.
- It needs a session id; an input without one is logged and never nudges.

Both the secret scan and the timing hook run on `PostToolUseFailure`, and each may print an `additionalContext`.
The Claude Code hooks reference (checked 2026-10-30) says that matching hooks run in parallel and that "when several hooks return `additionalContext` for the same event, Claude receives all of the values".
So each hook speaks for itself: the nudge does not include the scan's note, the scan does not include the nudge, and neither depends on the order in which they finish.

## Hooks live check

Hooks load only when a Claude Code session starts.
A plugin that was installed, enabled or updated inside a running session has no hooks in it, and the agent there still finds the `agent-steddy` command and works as if the guards, the meter and the task clock were on.
An agent that learned the cache path of one version also keeps calling that copy after an update, while the hooks run another.
So the command checks for both and says so.

**The marker.**
The Bash hook `tool_timing.py pre` runs before every command, the command's own included.
When the marker of its session, `sessions/<session id>` in the [local state](#local-state), is missing or differs from what the hook would write, it writes it:

```json
{"root": "/path/to/agent-steddy", "version": "<version>"}
```

- `root` is `CLAUDE_PLUGIN_ROOT` with its links resolved, and `version` is the `version` of `<root>/.claude-plugin/plugin.json`, `unknown` when that cannot be read.
- The file is named by `session_id` of the hook input, which the Bash tool also gives to every command as `CLAUDE_CODE_SESSION_ID`.
- The check comes before the write, so a session whose marker is right costs one small read.
  A write prunes the markers older than `MARKER_DAYS` = 30 days.
- The `pre` hook writes it, not only the session start, so a session whose hooks run has a marker by the time any command runs, also one that started before the plugin had the check.
- The write never blocks and never fails the hook; an error in it is dropped.

**The warning.**
Before it runs, a command of `agent-steddy` that has `CLAUDE_CODE_SESSION_ID` and a state folder reads the marker of its session and prints at most one line on stderr.
With no marker, the session's hooks did not run:

```text
agent-steddy: this plugin's hooks did not run in this session, so the guards, the meter and the task clock are off. The plugin was installed, enabled or updated after the session started: start a new Claude Code session in this project.
```

With a marker whose root is not the command's own (compared with links resolved), the hooks run another copy:

```text
agent-steddy: this is version <version> at <path>, but this session's hooks run version <version> at <path>; call `agent-steddy` by name, not through a cache path.
```

- The check never changes the exit code or what a command prints on stdout, and an error in it is silent: a marker that cannot be read gives no warning.
- Without `CLAUDE_CODE_SESSION_ID` (a person in a terminal) or without a state folder (a project that is not a git repo, where the Bash tool has no `CLAUDE_PLUGIN_DATA`) there is no check.
- `agent-steddy guard` does not check.
  Project scripts and the Check of a lesson eval call it, one call for each case, and its verdict comes from the line and the project config and not from the hooks.
  So a `deny` from `guard` shows that a rule holds and not that the hook runs; `metrics selftest` shows that.
- The marker lives in the state of the project the session started in, so a command run in another git repo after a `cd` looks in that repo's state, finds no marker and warns.
- A session that started before the plugin was updated to a version with this check runs hooks that write no marker, so a command of the new version warns that the hooks did not run; starting a new session is the right answer there too.

**The selftest line.**
`metrics selftest` does not print the warning.
It prints `selftest ok` and then one line on stdout that says the same thing, and its exit code stays 0 in each case:

```text
hooks live in this session: yes, version <version>
hooks live in this session: no, the plugin was installed, enabled or updated after the session started; start a new Claude Code session in this project
hooks live in this session: not checked (needs a Claude Code session, and a git repo for the project)
hooks live in this session: yes, version <version>, but this command is version <version> at <path>, not the copy at <path> that the hooks run; call `agent-steddy` by name, not through a cache path
```

## Meter

The meter gives the main session facts and no instructions.
Two hooks add its line, and neither can block:

- `scripts/gate_reminder.py` runs when a prompt is submitted (`UserPromptSubmit`), and it starts the task clock (see [Task clock](#task-clock)).
- `scripts/turn_meter.py` runs on `PostToolBatch`, which Claude Code fires once after each model turn whose tool calls finished: one event for four parallel calls, one for each of four sequential turns.
  Its output reaches the model, so the agent sees the numbers while it works, not only at the prompt.
  It prints nothing for a subagent, whose input carries an `agent_id`; the meter is the facts of the main thread.
  It does not touch the task clock and adds no learning loop line and no lessons: those stay with the prompt hook.

With the defaults each prompt, and each turn that used tools, gets one line, the meter, and nothing else:

```text
agent-steddy meter: context <N>k tokens | task <name or auto> <N> min | bash this session: <n> runs, <f> failed | verify: <last run X min ago, passed|failed | not run in this session> | branch <b>, <k> uncommitted files
```

A part is left out when it is unknown, and a line with no part is not printed.
`meter.enabled` set to `false` turns the line off in both hooks, and with it the [session description](#session-description).
Each part has its own source, and the code is `scripts/meter.py`:

- `context <N>k tokens` is the size of the main thread's context, in thousands of tokens, which the model cannot see by itself.
  When the hook input has `context_window.context_window_size` the part shows the window too, as `context 48k / 1000k tokens`.
  The hook reads the `transcript_path` of its input.
  The newest entry of type `assistant` whose `isSidechain` is not true and that has a `message.usage` gives the number: `input_tokens` + `cache_read_input_tokens` + `cache_creation_input_tokens`.
  An entry with no tokens (a synthetic one) is skipped.
  The hook reads only the last `CONTEXT_TAIL` bytes of the file (1 MB) and parses only the lines that name a usage, and no message content is ever read out.
  At the prompt the number is that of the last turn before it; at `PostToolBatch` the last assistant entry is the turn that has just run, so the number is current.
  The part is left out on the first prompt of a session, when the file is missing, or when no entry in the tail has a usage.
- `task <name or auto> <N> min` is the [task clock](#task-clock): the minutes since the pending task started.
  The name shows for a task named with `metrics start`; the auto task of the prompt hook shows as `auto`.
  The name is cut to 60 characters.
- `bash this session: <n> runs, <f> failed` counts the rows of the [tool timing log](#tool-timing) with the `session_id` of the hook input and no `agent_id`, which are the commands of the main agent.
  A subagent's commands are its own, and counting them would hide the retry loops of the main agent.
  Without a `session_id` the part, and the verify part, are left out.
  Only the last `TAIL` bytes of the log are read (256 KB, the constant of the premise nudge), so a very long session shows the count of the rows in that tail.
- `verify: ...` shows only when `verifyCommand` is set.
  It looks in the same rows, from any agent of the session, for the newest one whose command equals the verify command normalized as the log stores commands (a leading `cd <path> &&` dropped, relative paths, secrets redacted).
  It says how many minutes ago that run ended and whether it passed or failed, or `not run in this session`.
  `record finish` runs the verify command itself and not through the Bash tool, so only a run by a Bash call counts, and a call with other arguments, such as `--full`, is another command.
- `branch <b>, <k> uncommitted files` comes from one `git status --porcelain -b` call with a limit of `GIT_SECONDS` = 2 seconds.
  The count has one entry for each line of the status, so an untracked folder counts once, and a detached HEAD shows as `(detached)`.
  Outside a git repo, and when git is slow or fails, the part is left out.

The prompt hook prints these parts in this order, and nothing when all of them are empty; the turn hook prints only the meter line:

1. `reminder.text`, only when `reminder.enabled` is on (see [Gate reminder](#gate-reminder)).
2. The meter line, when `meter.enabled` is on.
3. The learning loop line, once, when the reminder or the meter is on: when a rule of the lessons file is due for promotion, or broke after its promotion and has no eval case, it reads `Learning loop: <n> rule(s) seen twice and not promoted (<keys>); <n> rule(s) broken after promotion (<keys>); run agent-steddy lessons check.`, with only the parts that apply.
   Each part names at most three keys, then `...`.
   The line is left out when nothing is due or broken, and when the lessons file cannot be read.
   A rule promoted to a [guard](#lessons-promote) is not broken, since the deny rule is its check.
4. The rules that match the prompt, only when `recall.prompt` is on (see [Gate reminder](#gate-reminder)).

The prompt hook does almost nothing else, since Claude Code discards the context of a `UserPromptSubmit` hook that reaches its timeout: it reads the config, the tail of two files, the names in the eval folder and runs one git command.
The turn hook does the same without the eval folder and the lessons, and runs after every turn, so both read only the tails of their files.
The same fail-open rules apply: a value of the wrong type is read as the default, a part that fails leaves only itself out, and any error leaves the prompt as it was.

### Task clock

The prompt hook starts the task clock that `agent-steddy metrics` reads, whether or not any part is on; the turn hook never does.
When no task is pending, the time of the prompt becomes the start of an auto task named `auto <time>` in `pending-task.json` (see [Local state](#local-state)).
`agent-steddy metrics start` names that task and keeps the prompt time as `prompt_start`; `metrics log` closes it and deletes the file.
A pending task is never replaced, so a second prompt of the same task keeps the first start.
The one exception is an auto task older than 12 hours, which was a prompt that never reached `metrics log`; the new prompt replaces it.
A turn that Claude Code opens only to deliver a background task's notification also fires `UserPromptSubmit`, with a prompt that starts with `<task-notification>`; it gets the parts and starts no clock, so `prompt_minutes` keeps counting from a prompt someone typed.

## Session description

`scripts/session_start.py` runs on `SessionStart`, for every source (`startup`, `resume`, `clear`, `compact` and `fork`).
When `meter.enabled` is on it adds a short description of the kit to the context, a few facts and no rule:

```text
The agent-steddy plugin is active in this project. Its hooks deny or ask about some commands, and say why. Each prompt, and each turn that used tools, brings an `agent-steddy meter:` line. It shows the context size, the task time, the Bash runs and failures, the last verify result, the branch and the uncommitted files. `agent-steddy record finish <branch>` runs `<verify command>` and merges the branch without pushing.
```

- The last sentence is there only when `verifyCommand` is set; a command longer than 100 characters is cut and ends with `...`.
- The text names neither the gates skill nor the walls file: Claude Code already lists every skill to the model, and the walls come through `CLAUDE.md` (see the [README](../README.md#set-it-up-with-your-agent)).
- The [resume pointer](#resume-notes) comes first, when the branch has a note.
- It needs no git: a project that is not a repo still gets the description.
- `meter.enabled` set to `false` leaves out the description and keeps the pointer.

## Guided subagents

`scripts/subagent_start.py` runs on `SubagentStart`, when a subagent starts.
A weaker model (Sonnet, Haiku) does better with a frame, so the hook gives each guided subagent `reminder.text`, the seven gates by default, as context before its first prompt.
The main session does not get that text: `reminder.enabled` is the switch of the main session only, and this hook ignores it.

- A subagent is guided when its `agent_type` matches a pattern of `guided.agents` (an `fnmatch` pattern, `["*"]` by default; a plugin's agent is named `<plugin>:<name>`).
  `[]` guides none.
- The built-in read-only types are never guided, whatever the patterns say: `Explore`, `Plan`, `statusline-setup` and `claude-code-guide`.
  They are the constant `BUILT_IN` in `scripts/subagent_start.py`.
- An empty `reminder.text` adds nothing, and the text is cut to `LIMIT` = 10,000 characters, which is what Claude Code takes as context from one hook.
- The hook cannot block a subagent, never blocks, and exits 0 whatever happens.
- An agent file can also name the method itself with `skills: [agent-steddy:gates]` in its frontmatter, which Claude Code preloads; see the [templates](../templates/README.md#optional-frontmatter).

## Gate reminder

The gate reminder is the guided main session: the gates in front of the agent on every prompt, for a main model that does better with a frame.
It is off by default, since a strong main model decides the steps itself and gets the meter instead.
Two keys turn it on:

- `reminder.enabled` set to `true` adds `reminder.text` to the context of every prompt, first, before the meter line.
  The default text lists seven gates: intake, recall, shape, act, prove, record and deliver.
  A project writes its own text, for example one that names its own gates document; an empty text adds nothing.
  The same text goes to the guided subagents (see [Guided subagents](#guided-subagents)), whatever this key says.
- `recall.prompt` set to `true` adds the rules that match the prompt, last, whether or not the reminder is on: a line `Lessons that may apply to this prompt (agent-steddy lessons find; read the whole entry in the lessons file before you lean on one):`, then the lines of [lessons find](#lessons-find) for at most three rules.
  A rule is added only when it shares two search terms or more with the prompt (one, for a prompt of a single term), so a short prompt such as `continue` adds nothing.
  A turn that only delivers a background task's notification gets no lessons.
  With the key off the agent pulls the same rules with `agent-steddy lessons find`, which the [lessons skill](../skills/lessons/SKILL.md) tells it to do.

A project that wants the guided main session sets both keys to `true`:

```json
{ "reminder": { "enabled": true }, "recall": { "prompt": true } }
```

## Command line

`bin/agent-steddy` is the command for what a hook cannot do: name a task, write a line to the metrics file, show a report.
Claude Code puts the `bin/` folder of a plugin on the `PATH` of the Bash tool while the plugin is enabled, so an agent runs it as a bare `agent-steddy`.
Claude.ai and Cowork do not install a plugin that has a top-level `bin/` folder, so the plugin installs in Claude Code only.
In a Claude Code session the command also warns on stderr when this plugin's hooks do not run there: see the [hooks live check](#hooks-live-check).
The command only dispatches to `scripts/cli.py`, which runs isolated (`python3 -I`) like the hooks.

The Bash tool does not give `CLAUDE_PROJECT_DIR` to the commands it runs.
So the command finds the project itself: `CLAUDE_PROJECT_DIR` when it is set, else the nearest folder from the working directory up that has `.claude/agent-steddy.json` or `.git`.
It reads the project config from there, and every path it writes comes from that config.
A command that is refused prints the reason on stderr after `agent-steddy: refused:` and exits 1.
The refusals that ask for another key, When, target or task name (a rule with no key or no When, a bad key, a retired key, a new key that looks like a recorded rule or whose closest rule is promoted, a promotion or a retirement that is not allowed, a `metrics log` of a task that still has its auto name, and a `metrics log` without `--minutes` of a clock that ran more than a working day) exit 2, the code of a usage error, so a caller can tell them from a failed record.
`lessons eval` exits 1 when a case fails or a case file is broken, so it can run in a verify command or in CI.
`agent-steddy guard "<command line>" [--agent <type>] [--expect deny|ask|allow]` prints the verdict the Bash guard would give that line, `deny: <reason>`, `ask: <reason>` or `allow`, from the built-in rules and the project config; `--agent` judges it as a subagent of that type.
It exits 0, and with `--expect` it exits 1 unless the verdict is the expected one, so a lesson eval's Check can show that a deny rule stops the recorded failure.
The line is one quoted argument, so the guard of the session that runs `agent-steddy guard` does not read it as a command.
`pause` and `resume` exit 2 as well when there is no branch or repo to work with: a detached HEAD, a repo with no commit, a project that is not a git repo, a `resume.folder` outside the project.

### Guard cases

`agent-steddy guard --cases [<file>]` runs a list of recorded command lines through the same guard, and checks each against the verdict written beside it.
A project keeps the lines that its deny and ask rules were written for, and runs the command in its verify command, so a config edit or a plugin update that changes a verdict fails the verify.
The file is `<file>`, a path relative to the working directory, else `records.guardCases` (`docs/agents/guard-cases.txt` by default), relative to the project root.

```text
# the project's own deny rule
deny acme-cli config push --yes
# a deploy: the main session runs it, a subagent asks
allow make deploy
ask @acme-web make deploy
```

- A case is one line, `<deny|ask|allow> [@<agent-type>] <command line>`: the verdict the guard must give, an optional agent type that judges the line as a subagent of that type (the main session without it), and the command line, as `agent-steddy guard` takes it.
  A blank line and a line that starts with `#` are skipped; a `#` later in a line belongs to the command line.
- It prints one line for each case whose verdict differs, `FAIL line <n>: want deny, got allow: <the case after its verdict>`, then `guard cases: <passed> passed, <failed> failed`, and exits 1 when any failed and 0 when none did.
- It refuses with exit 2, before it runs any case, when the file is missing or unreadable, or when a line is malformed: it starts with another word than the three verdicts, has a `@` with no agent type, or has no command line.
  The reason names the file and the line number.
- A file with no case passes with `guard cases: 0 passed, 0 failed`, so a project that wants to be sure the file is read checks that its summary has a number above zero.

## Metrics

`agent-steddy metrics` measures the work.
It writes to `records.metrics`, a JSON lines file that the project commits, and keeps the clock of the task in progress in the [local state](#local-state).

| Command | What it does |
| --- | --- |
| `metrics start "<task>" [--force]` | Names the task and starts its clock. It refuses when a named task is already running, so a sub-agent that reads the gates does not restart the clock of the task it works for; `--force` replaces it. |
| `metrics log --size S\|M\|L --type new\|feedback --verify-first-pass yes\|no [--task T] [--roles a,b] [--agents N] [--minutes N] [--exposed N]` | Appends one line to the metrics file and deletes the clock. `--task` defaults to the name given to `start`, and is required while the task still has its auto name: the command then [refuses](#named-rows); `--minutes` replaces the clock, and is required when the clock ran more than a working day: the command then [refuses](#open-clocks). |
| `metrics report [--weeks 8]` | Prints a table per week of tasks (count, median minutes by size, median prompt minutes, defects found by the owner per task, share of first-pass verifications) and below it the rows whose minutes are over a working day, as [clocks that may have been left open](#open-clocks), a table per week of commits by conventional prefix, with the share of fixes as rework, and then [verdicts](#verdicts) on the last two weeks that have tasks. |
| `metrics slow [--days 7] [--top 10]` | Prints the Bash commands of the [tool timing](#tool-timing) log grouped by key, by total time and by count. A command line is keyed by its heaviest known step, else by the chain of its steps. |
| `metrics selftest` | Checks the installed scripts on temporary files and prints `selftest ok`, then one line on whether this plugin's hooks run in the session (see the [hooks live check](#hooks-live-check)). |

A line of the metrics file has these fields: `date`, `task`, `type` (`new` for a fresh request, `feedback` for an owner round on earlier work), `size`, `roles`, `agents`, `minutes`, `prompt_minutes`, `exposed` (defects the owner found in work that was already delivered), `verify_first_pass`.

There are two clocks, both in local time:

- `minutes` runs from `start` to `log`, which is the work itself.
  When `start` was never called it runs from the auto start that the [prompt hook](#task-clock) wrote, and `log` then needs `--task` to name the row.
- `prompt_minutes` runs from the prompt that began the work to `log`, so it includes the discussion before `start`.
  It starts at the auto start, which `start` keeps as `prompt_start`, and an auto start that only `log --task` names is still the prompt time.
  It is `null` when there was no auto start, as for a second task of the same prompt (`log` deletes the clock), and when the auto start is older than 12 hours: that was a prompt that never reached `log`, and it is not the prompt of the task being logged now.
  A stale auto start also gives a `null` for `minutes`, unless `--minutes` is given.
- A clock that ran more than a working day is [refused](#open-clocks) at `log` unless `--minutes` is given.
- The weekly table of the report shows medians, since one row from a clock left open would decide a mean: `med_min(S/M/L)` is the median of `minutes` for each size, and `med_prompt_min` the median of `prompt_minutes` over the lines that have it.
  `exposed/task` is still the mean of the week, and `verify_1st_pass` its share.

`metrics log` does not need the clock: with `--task` and `--minutes` it works in a project that has no local state.
`start` needs it and refuses without one.
A line that is not a JSON object with a `date` is skipped by the report.

### Named rows

A row of the metrics file is named for what was done, so `metrics log` refuses a row that would carry the placeholder name.
When the pending task still has its auto name (`auto <time>`, from the [prompt hook](#task-clock)) and `--task` is missing or empty, the command writes nothing, keeps the clock, exits 2 and says:

```text
agent-steddy: refused: the pending task is still named "auto <time>": pass --task "<what was done>" (or name it earlier with `agent-steddy metrics start "<task>"`); nothing was written and the clock is kept
```

Run it again with `--task`, or after `metrics start`, and the same clock logs the row.
A task named by `start` logs without `--task`, and `--task` is accepted whatever the pending name is.
A project with no clock at all and no `--task` gets the older refusal, `no task: ...`, with exit 1.

### Open clocks

A task clock that stays open over a night or a multi-day session gives a row of thousands of minutes, and one such row is enough to move a whole week.
So `metrics log` refuses a clock that has run more than a working day, while the agent still knows how long it really worked.
A working day is `OPEN_CLOCK_MINUTES` = 480 minutes, a constant at the top of `scripts/metrics.py` that the refusal and the list below use by name.
When `--minutes` is missing and the clock of the row (`minutes`, from `start` or from the auto start) ran more than that, the command writes nothing, keeps the clock, exits 2 and says:

```text
agent-steddy: refused: the clock has run <n> minutes, more than a working day (480): it was probably left open over a break. Pass --minutes <active minutes>, your honest estimate of the time spent working on it; nothing was written and the clock is kept
```

Run it again with `--minutes <active minutes>`, and the same clock logs the row with that number.
A `--minutes` that is given is taken as it is, whatever the clock says, and `prompt_minutes` still counts from the prompt, so a long discussion before `start` is not an open clock.
A clock of exactly 480 minutes logs; one of 481 does not.

The report lists the rows that are over the same line, below the weekly table and for the weeks the table shows (`--weeks`), so that an old bad row, or a row from before this check, is seen and its number can be corrected by hand in the metrics file:

```text
Clock left open? Rows with more than 480 minutes (if so, correct the number in the metrics file):
  2026-10-13    6928  fix the build
```

Each line has the date, the minutes and the task.
The list is left out when no row is over the line.

### Verdicts

The medians of the weekly table move from week to week even when nothing changed, so the report ends with a verdict on the last two weeks that have tasks (among the `--weeks` the tables show; they need not be neighbors).
It compares minutes for each size, S, M and L, and the share of tasks whose first verification run was green:

```text
Verdicts, 2026-W43 vs 2026-W44 (rule: ...)
  metric            2026-W43            2026-W44            verdict
  minutes S         median 12 (n=6)     median 9 (n=7)      faster
  minutes M         median 30 (n=3)     median 25 (n=5)     inconclusive
  minutes L         - (n=0)             - (n=0)             inconclusive
  first-pass share  67% (n=9)           80% (n=10)          no measurable difference
```

The rule is printed in the header line of the section, and it is the whole rule:

1. A week with fewer than 5 tasks of that size makes the verdict inconclusive.
   For minutes, a task counts when it has a number of minutes; for the share, every task of the week counts.
2. Otherwise the two weeks' medians are compared.
   When they differ by less than 0.5 x the larger of the two weeks' interquartile ranges (`statistics.quantiles` with `n=4`, its default exclusive method), the verdict is no measurable difference; equal medians are never a difference.
3. Otherwise the verdict is faster or slower for minutes (lower is faster), and better or worse for the share (higher is better).

The two numbers, 5 and 0.5, are the constants `MIN_TASKS` and `IQR_SHARE` at the top of `scripts/metrics.py`; the rule is written nowhere else.
For the share, each task counts 1 (first pass green) or 0, and the share itself stands where the median stands, because the median of a column of 0 and 1 only says which side of a half the share is on.
The interquartile range of those 0 and 1 values is about 1 when the share lies between a quarter and three quarters, and 0 or a small fraction outside that band (computed for 5, 10, 20 and 40 tasks), so a share in the middle needs a big move before it is called better or worse, and a share near an edge needs a small one.
The verdict says nothing about why the numbers moved, and with 5 or 6 tasks a week one slow task can still decide it; read it next to the table.
A section with fewer than two weeks that have tasks says `needs two weeks with tasks`.

## Records

`agent-steddy record` writes down what a task decided and learned, and ends it.

| Command | What it does |
| --- | --- |
| `record decision "<area>" "<text>"` | Appends `- [area] text` to `records.decisions`. The area is a short tag of letters, digits, spaces and `_ . / -`; the area and the text are one line each. A missing file is created with a short header. |
| `record lesson --task T --roles a,b --worked W --exposed E --rule R --key K --when W [--rule R2 --key K2 --when W2] [--from owner\|review] [--new]` | Puts an entry at the top of `records.lessons`, above the older ones: a heading `## <date> - <task> - roles: a, b`, the lines Worked and Exposed, and a Rule line for each rule with its When line below it. A rule other than `none` takes a key and a When, see [Learning loop](#learning-loop). A missing file is created from a template: a title, the entry format in a code fence, and how a repeated rule moves up. A heading inside a code fence is not an entry. |
| `record finish <branch> [--full] [--no-verify]` | Verifies a branch and merges it into `workingBranch`, and deletes the branch's [resume note](#resume-notes), see below. |

`record finish` is the merge at the end of a task, and it never pushes.
It refuses when the branch does not exist, is the working branch, or does not fast-forward onto it, and when the working tree has uncommitted or untracked files.
Then:

1. It checks out the branch, runs `verifyCommand` through a shell in the project root, and goes back to the branch it came from, so the proof is of the branch itself.
   `--full` appends ` --full` to the command, for a verify script that scopes itself to what the branch changed and checks everything with that flag.
2. When the command fails it merges nothing, keeps the branch, and prints the last 40 lines of the output.
3. When it passes it checks out `workingBranch`, merges the branch with `git merge --ff-only`, and deletes the branch with `git branch -d`.
4. It then deletes the branch's [resume note](#resume-notes) when there is one, and says so.
   A note kept in the repo (`resume.folder`) does not count as an uncommitted file in the clean-tree check, so it never blocks the merge.
   When that note was committed, the deletion is left uncommitted and the output says to commit it by path.
   A note that cannot be deleted never undoes the merge; the output says it was not cleared.

With no `verifyCommand` nothing proves the branch, so the command refuses unless `--no-verify` is given.
With a `verifyCommand`, `--no-verify` is refused: a gate the project set is not skipped by a flag.
The command runs git itself and not through the Bash tool, so the Bash rules do not see it; it uses only `switch`, `merge --ff-only` and `branch -d`.

## Resume notes

A task that stops before it is done leaves a resume note, so the next session carries on from what is on disk and does not redo it.
`agent-steddy pause` writes the note, `agent-steddy resume` reads it, and a `SessionStart` hook points at it.
The method for when to pause and how to pick up is in the [gates skill](../skills/gates/SKILL.md#pause-and-pick-up).

There is one note per branch, in the file `<branch with "/" replaced by "__">.md`, so the note of `feat/x` is `feat__x.md`.
Two branch names that map to the same file name (`feat/x` and `feat__x`) share it, and a note is shown only for the branch its `Branch:` line names, so the other branch sees no note.
The folder is `resume.folder` of the project, else `resume/` in the [local state](#local-state): never committed and shared by every worktree of the repo.
Notes kept in the project are not committed by the kit either; the project commits them by path when other machines should see them.

| Command | What it does |
| --- | --- |
| `pause --intent I --done D --next N [--open O] [--pitfalls P] [--files a,b]` | Writes the note of the checked out branch and replaces the branch's older one. `--intent`, `--done` and `--next` are required single lines; `--done` says what is done and how it was verified, with the ladder level. `--open` and `--pitfalls` are single lines, `--files` is a comma separated list, and each one left out reads `none`. It commits nothing, and for a note kept in the repo it says to commit the file by path. |
| `resume [--branch B]` | Prints the note of the branch (the checked out one by default), then what changed since it, then a reminder that the note is a claim. |
| `resume [--branch B] --clear` | Deletes the note. A branch with no note is not an error. |

`pause` exits 2, writing nothing, on a detached HEAD, in a repo with no commit and outside a git repo; `resume` exits 2 on a detached HEAD without `--branch` and outside a git repo.
An empty or multi-line value exits 1, like the other commands, and so does a value that holds a secret (the patterns of the [secret output scan](#secret-output-scan)): a note can be committed and shared, so `pause` names the pattern, never the value, and writes nothing.
`resume` for a branch with no note prints that and exits 0.

The note has a fixed shape (the date is local time):

```text
# Resume note: feat/x

- Date: 2026-10-30 14:05
- Branch: feat/x
- HEAD: <the full commit hash> <its subject>
- Base: main (merge base <12 characters of the hash>)

## Committed since the base
<git diff --stat from the merge base to HEAD, or none>

## Uncommitted files
- M path
- ?? path

## Intent
## Done and verified
## Open decisions
## Next step
## Key files
## Pitfalls
```

- The base is `workingBranch`.
  When that branch does not exist the note says so and has no diff.
  A long `git diff --stat` keeps its first lines and its summary line.
- The uncommitted files are the `git status --porcelain` lines, untracked files included, and the note folder itself is left out when it is in the repo.
- `resume` prints the note as written, then `Since the note`: the commits after the note's HEAD (`git log --oneline <head>..<branch>`) and the uncommitted files now, then one closing line: the note is a claim, not evidence; check Done against git and run the verify command (`verifyCommand` when set); do not redo what git shows is done.
  When the note's HEAD is not an ancestor of the branch (a rebase or a reset), or is not in the repo at all, it says so and names `git log <workingBranch>..<branch>` instead.
  For another branch than the checked out one (`--branch`) the uncommitted files are not listed, since they belong to the checkout.
- The note is written by `pause` and meant to be read by `resume`; a note edited by hand still prints, and one with no `HEAD:` line has no `Since the note` list.

`scripts/session_start.py` runs on `SessionStart`, for every source (`startup`, `resume`, `clear`, `compact` and `fork`); `compact` is the one that matters most, since the context was just summarized.
When the checked out branch has a note it adds one line to the context, before the [session description](#session-description): `Resume note for <branch> from <date>: run agent-steddy resume before you start.`
It adds no pointer otherwise, and it calls git only when the note folder holds a note.
It fails open: an error, a broken config, an unusable `resume.folder`, a detached HEAD and a project that is not a git repo give no pointer, and it exits 0 whatever happens.

## Learning loop

A rule that repeats is worth more than a rule written once, so the kit counts the repeats and writes the promotion.
A rule is only worth anything when it is in front of the agent at the moment it applies, so each rule also says when it applies, and `lessons find` and the prompt hook fetch it by that.
The counting needs a name for each rule: the key.

### Rule lines, keys and When lines

An entry has one Rule line per rule.
Each has an optional key right after `Rule`, a When line below it, a From line when the owner or a review found it, and the markers the commands write at its end:

```text
## 2026-10-30 - fix the footer - roles: web, docs
- Worked: the brief named the files
- Exposed: a commit took a neighbor's file
- Rule [commit-by-path]: commit by path, never git add all [promoted -> docs/agents/roles/web.md]
  - When: about to stage and commit files while other agents work in the same tree
  - From: owner
- Rule [name-the-clock]: name the task clock at intake [retired -> metrics-start-first]
  - When: a task starts and the clock still has its auto name
```

- A key is a lowercase slug, `[a-z0-9]+(-[a-z0-9]+)*`, at most 40 characters.
- The When line, `  - When: <text>` right below the Rule line, is the situation the rule applies to, written in the words an agent would use when it comes up: "about to report that a test run passed from a command whose output went through a pipe", not a label such as "exit codes".
  `lessons find` and the prompt hook match it, so a rule with no When line can only be found by its own text.
- The From line, `  - From: owner` or `  - From: review`, says that the owner or a review found what the rule is about; no line means the agent found it.
  `lessons find` names it, since a rule the owner had to give is the one they should not have to give twice.
- The two detail lines may come in any order; the first line below a Rule line that is neither ends them.
- A rule of `none` (any case) needs no key and no When, and a key or When passed with it is ignored.
- A line with no key, as in a file from before keys, still parses; `lessons check` lists it with a suggested key, and adding the key to the line by hand migrates it.
  A line with no When, as in a file from before 0.5.0, still parses too; `lessons check` lists the key, and adding the When line by hand migrates it.
- The marker ` [promoted -> <path>]` is written by `lessons promote`; the path is relative to the project root, and for a guard it reads ` [promoted -> guard: <pattern>]`.
  A key is promoted when any of its Rule lines carries the marker, and a promoted key is never due again.
  `promote` marks every line of the key, so a line of a promoted key with no marker was recorded after the promotion: the rule [broke after its promotion](#broken-after-promotion).
- The marker ` [retired]`, or ` [retired -> <key>]` when another rule replaced it, is written by `lessons retire`; a key is retired when any of its lines carries it.
  A retired rule is never due or broken, `find` and the prompt hook leave it out, and `record lesson` refuses its key.
- The roles of an entry are read from its heading, so name them as the role cards are named: `web` for `docs/agents/roles/web.md`.
- The newest entry of a key is the one with the latest date, and the one higher in the file when the dates are equal.

### Recording a rule

`record lesson` with a rule other than `none` and no `--key` writes nothing, exits 2 and prints the closest recorded rules, up to five, each as `<key> (seen <n> times): <newest rule text>`, then `re-run with --key <existing> if it is the same rule, or --key <new-slug> if it is new`.
With no keyed rule recorded yet it says so and asks for a new slug.
The ranking is the mean of two numbers from 0 to 1 for the rule texts: the `difflib` ratio of their words, and the share of words they have in common; the best score of the key's entries counts, and ties go by key.
It is a rough aid for choosing, not a decision.

`--rule`, `--key` and `--when` repeat, one of each per rule and in the same order, so one task can keep several rules; a count that differs exits 2 and writes nothing, and so does a key given twice.
A rule of `none` stands alone.
`--from owner` or `--from review` writes a From line under every rule of the entry.

Two more refusals keep a repeat from hiding under a new name, both exit 2 and write nothing:

- A retired key: `<key> is retired by <other>; record the rule under <other>`.
- A new key, one that is not in the file yet, unless `--new` is given.
  The rule and its When line are compared with every recorded key that is not retired, and the key scores as its best entry, a rule text with its When line.
  This ranking is not the one above: both texts become sets of search terms, the words of `lessons find` with function words dropped and a crude stem, and the score is their cosine, the terms they share over the square root of the product of the two set sizes, from 0 to 1.
  A rule that shares no term is not close, so it is never listed.
  The key is refused when the closest rule scores `NEAR` or more, 0.38, or `PROMOTED_NEAR` or more, 0.30, when that rule is promoted; both are constants in `scripts/lessons.py` and not config keys.
  `NEAR` was calibrated on five real lessons files: six pairs of one rule recorded under two keys scored 0.39 to 0.59, only six of the other 19,700 pairs of keys scored 0.38 or more, and replayed in date order, 2 of 199 new keys would have been refused.
  `PROMOTED_NEAR` sits 0.05 below the score of a real promoted rule that broke again and was recorded under a new key, 0.35 at its weakest; with it, replayed in date order, 5 of the 199 new keys would have been refused by either line, and 35 if any score counted.
  The refusal lists the three closest rules, each as `<key> (seen <n> times, promoted -> <path>): <newest rule text>` with the promoted part only for a promoted rule, then says to re-run with `--key <existing>` when it is the same rule, or with `--new` when it is a different one.
  When the closest rule is promoted the refusal says so and names its target, and the way on for the same failure is `--key <promoted key>`, a break after its promotion.
  The line is lower for a promoted rule, since a promoted rule that breaks again is the repeat that most needs to be seen; a refusal at any score would fire so often that `--new` would become a reflex.
  Two rules that share only a sentence frame ("about to run X, before Y") score low, and two that share their situation and most of their words score high.
  The measure is lexical, so a rule that says the same thing in other words, in another situation, still passes under a new key.

After writing with a key, the command counts the entries that carry it.
At two or more, and when the key is not promoted, it prints `<key> is now seen <n> times`, the command `agent-steddy lessons promote <key> --to <role>` with the role that the headings of those entries name most often, the roles with their counts, and a line that a rule about safety, data or money goes `--to walls` instead.
When the key is promoted, it prints `<key> is seen again after its promotion to <path> (<n> times in all)` and the two lines of [Broken after promotion](#broken-after-promotion).
The threshold is the constant 2 in `scripts/lessons.py`; it is not a config key.

### Broken after promotion

A promoted rule recorded again broke after its promotion.
The method says such a rule needs a check that a machine runs, not another note, and that the check counts as enforced only after it failed on the recorded error.
So the kit keeps the rule on the list until it has a [lesson eval](#lesson-evals) case: a file in `records.evals` with `- Key: <key>`, usually with a Check command that runs the check on the recorded failure.
Until then `record lesson` prints the notice, the prompt hook names the key, and `lessons check` lists it.
A rule promoted to a guard (see [lessons promote](#lessons-promote)) is the exception: the deny rule is the machine check, so recording it again does not list it as broken.
The notice then says that the repeat took a form of the command that the pattern does not match: widen the pattern, and add the form to the guard cases file.

### lessons check

| Command | What it does |
| --- | --- |
| `lessons check` | Prints five sections and exits 0, a report and not a gate. Each section says `none` when it is empty. |
| `lessons check --quiet` | Prints the one line that the prompt hook adds, and nothing when no rule is due or broken. |

1. Due: every key seen twice or more and not promoted or retired, with its dates, its tasks, its roles and the promote command.
2. Broken after promotion: every promoted key recorded again since its promotion, with no eval case, with the target, the dates and tasks of the new lines, and what to add.
3. No When: every keyed rule that is not retired and has no When line on any of its lines, with the entry to add it to.
4. Unkeyed: every Rule line with no key and a rule other than `none`, with a suggested key (the first four words that are not common function words, joined by hyphens), and the pairs of those lines whose rule texts look alike (the same score as above, from 0.45), at most ten.
5. Cards to prune: each card of `records.roles` whose `## Pitfalls` section has more than 12 bullets, and the pairs of pitfalls in one card that look alike, at most ten a card.
   Only the first line of a top-level bullet counts, a `(lessons: ...)` note is left out of the comparison, and a placeholder bullet (`None recorded yet ...` or one in angle brackets) is not a pitfall.

### lessons find

`lessons find "<query>" [--top 5]` prints the recorded rules that fit a task, best first, two lines each:

```text
commit-by-path (seen 2 times, promoted -> docs/agents/roles/web.md, from the owner): commit by path, never git add all
  when: about to stage and commit files while other agents work in the same tree
```

- Each key that is not retired is one document: the words of the key, every rule text and every When line of its entries.
- The query and the documents are cut into search terms: words in any script (Vietnamese keeps its letters), lower case, common function words dropped, and a crude stem that drops `-ing`, `-ed` and a plural `-s`.
- The score is BM25 with `K1` 1.5 and `B` 0.75, constants in `scripts/lessons.py`; only keys that share a term with the query are listed, ties go by key.
- With no match it says so and suggests the words of the situation, such as the command, the file or the step.

Gate 2 runs it with the goal and the plan in a sentence, and the brief template has the orchestrator run it for each unit; the prompt hook runs it on the prompt when `recall.prompt` is on (see [Gate reminder](#gate-reminder)), and the [lessons skill](../skills/lessons/SKILL.md) tells the agent to run it before a change that is not trivial, after a failure and after a correction.
It reads only the lessons file, so it is as good as the When lines are: write them in the words of the moment the rule applies.

### lessons promote

`lessons promote <key> --to <role|walls> [--text "<final wording>"] [--force]` moves a rule up, and `lessons promote <key> --to guard --pattern "<command pattern>" [--text "<reason>"] [--force]` turns it into a guard:

1. `--to <role>` appends `- <text> (lessons: <date>, <date>)` as the last bullet of the `## Pitfalls` section of the card `<records.roles>/<role>.md`; the section is added at the end when the card has none, and a placeholder bullet of the section is replaced.
   The card must exist, or the command exits 2 with a hint to copy `templates/roles/role-card.md` from the plugin.
2. `--to walls` appends the same bullet to `records.walls`, and creates it with a short header when it is missing.
3. The text is `--text`, else the rule text of the newest entry of the key; the dates are those of every entry of the key, oldest first.
4. Every Rule line of the key then gets ` [promoted -> <path of the card or the walls file>]`, and the command prints what it wrote and where.

A rule that keeps repeating is better enforced by a hook than by text, so `--to guard` writes three things:

1. The pattern, as `{"match": "<pattern>", "reason": "Recorded rule <key>: <text>"}`, at the end of `commands.deny` in `.claude/agent-steddy.json`.
   A missing file is created with only that key, and the other keys of an existing file stay.
   The file is written again with two space indents, since JSON keeps no layout.
2. The line `deny <pattern>` at the end of the guard cases file (`records.guardCases`), created with a one line header comment when it is missing, so `agent-steddy guard --cases` keeps the rule honest.
3. The marker ` [promoted -> guard: <pattern>]` on every Rule line of the key.

A pattern is the program and the words after it, as in [Command matching](#command-matching), such as `acme-cli config push`.
Before it writes anything the command asks the Bash guard about the pattern as a command line, with the new rule added, and refuses unless the verdict is deny.
A rule or a case that is already in the file is not added a second time, and the output says so.

It refuses, exit 2 and nothing written, an unknown key, a key seen less than twice (unless `--force`), a key that is already promoted or retired, a role with no card or a name that is not a file name, and a text that is empty, on more than one line or holds a marker.
With `--to guard` it also refuses a missing `--pattern`, and `--pattern` with any other target; a pattern that is empty, on more than one line, that starts with `@` or `#`, or holds `]` or a marker; a pattern that the guard does not deny; and a config file that cannot be read, is not valid JSON, is not an object, or has a `commands` or `commands.deny` of another type, which is never overwritten.
`--force` lifts only the count.
It reads the lessons file and the targets, writes the targets, then writes the lessons file; two agents promoting at the same moment could lose a change.

### lessons retire

`lessons retire <key> [--by <key>]` marks a rule that no longer holds: every Rule line of the key gets ` [retired]`, or ` [retired -> <key>]` when `--by` names the rule that replaced it.
It refuses, exit 2 and nothing written, an unknown or retired key, and a `--by` that is the key itself, is not recorded or is retired.
A promoted rule keeps its bullet in the role card or the walls file, and the command says where, since editing that bullet is a judgment.

### Lesson evals

A lesson eval is a stored case that shows a recorded rule still holds; `lessons eval` runs them after a plugin update, a model change or a change to the role cards, and a project can add it to its verify command.
A case is one Markdown file in `records.evals`:

```text
# Report an eval run only from its result file

- Key: capture-exit-status
- Kind: seen
- Check: bash tests/evals/exit-status.sh

## Prompt

Write a shell script that runs `make eval` three times and prints which runs passed.

## Criteria

- It reads each run's exit status on the line right after the command, before any other command.
- It reports a pass only after reading the run's result file.
```

- `Key` is the rule's key in the lessons file, and `Kind` is `seen` for the failure the lessons recorded or `new` for a task the agent has not met, so a pass shows that the rule generalized and was not only remembered.
  Keep one of each for a promoted rule.
- A case has a `Check`, or a `## Prompt` and a `## Criteria` section, or both; the fields are read from the bullets before the first `## ` heading.
- A `Check` is a shell command run in the project root with a 600 second limit; exit 0 means the rule held, and a failure prints its exit code and the last ten lines of its output.
  The kit's `bin/` folder comes first on its `PATH`, so `agent-steddy` in a Check is the kit that runs the eval, in a Claude Code session or not.
  For a rule that a deny rule, a hook or a test enforces, the Check runs that check on the recorded failure, for example `- Check: agent-steddy guard "pnpm vitest run | tail -20 && git commit -m x -- a.ts" --expect deny`.
- A case with no Check is listed as `REVIEW` and does not fail the run, unless `--judge` is given: then `claude -p` writes an answer to the prompt, given the project's walls file and the lessons that `lessons find` returns for the prompt, and a second `claude -p` judges the answer against the criteria and replies `PASS` or `FAIL` with one line of reason.
  The answer is written with what recall would give a real agent, so a case fails when the rule is not found as well as when it is not applied.
  The answering call starts with one line saying it has no tools and must write the deliverable itself; it does not tell the model to apply the lessons.
  A judged verdict is one sample of a model: rerun a `FAIL` and read the answer before you act on it, and read the reason line of a `PASS` too.
- `--model <model>` sets the model that answers, to compare models; the judge stays on Claude Code's default model.
  Both calls run in an empty temporary folder with no tools, no saved session and no settings (`--tools "" --no-session-persistence --setting-sources "" --strict-mcp-config`), so no project hook fires and no task clock starts.
  Each call costs tokens, which is why judging is a flag.
- `--bare`, with `--judge`, answers without the walls file and the lessons, and says so in the summary.
  Run it once on a new case: a case that passes bare does not show that the lesson works, since the model gets it right on its own in a short clean prompt; keep it as a guard against a regression, and give the rule a machine check when the failure came from a long session.
- `--key <key>` runs the cases of one key.
- The report has a line per case (`PASS`, `FAIL`, `REVIEW` or `BAD` for a case file with a problem), then a summary by kind: `seen: <passed> of <ran> passed; new: ...`.
  It exits 1 when a case failed or is broken.

## Command matching

A command pattern is a few words, such as `"acme-cli config push"`.
It matches a simple command when the program's basename equals the first pattern word.
The command's positional words are the words that do not start with `-`, after the program.
The remaining pattern words must appear in order among the positional words; other words may sit between them.
So `acme-cli --debug config push --yes`, `acme-cli --workdir app config push` and `/usr/local/bin/acme-cli config push` match, and `acme-cli config list` does not.
A line is split into simple commands at `;`, `&&`, `||`, `|`, `&`, newlines, backticks and `$(`, so `cd app && acme-cli config push` matches too.
Quoted text is never a command, so `echo "acme-cli config push"` does not match.
Heredoc bodies and comments are skipped.

Wrappers are looked through, at the start of a simple command and in any order:

- leading `NAME=value` assignments;
- `env`, `sudo`, `command`, `nohup`, `time`, `nice` and `exec`, with their options (`env -i FOO=1`, `sudo -u root`, `nice -n 10`) and, for `env` and `sudo`, assignments;
- the package runners `npx` and `bunx`, and `exec` and `dlx` of `npm`, `pnpm` and `yarn`, with their options (`npx --yes`, `pnpm --filter web exec`, `npm exec -w app --`); a version after the package is dropped, so `npx acme-cli@2 config push` runs `acme-cli config push`;
- the shell keywords `!`, `{`, `if`, `then`, `elif`, `else`, `while`, `until` and `do`.

The script of `bash -c`, `sh -c` and `zsh -c` (also `-lc` and similar option clusters) is checked as its own command line, up to three levels deep.
So `sudo -u root env FOO=1 acme-cli config push`, `pnpm exec acme-cli config push` and `bash -lc "cd app && acme-cli config push"` all match the pattern above.
A pattern is unwrapped the same way, so `"npx acme-cli config push"` is the same pattern as `"acme-cli config push"`.
A wrapper word further along does not count: `echo sudo acme-cli config push` does not match.

Limits to know:

- A pattern can match too much: `cli config push` also matches `cli config list push`, because the words only have to appear in order.
  Write the pattern with the fewest words that name the command.
- Commands that run other commands are not looked through: `xargs`, `find -exec`, `eval`, `watch`, shell scripts run by path, and a `$(...)` inside double quotes.
  Neither are package scripts (`npm run deploy`), a tool run by name through the manager (`pnpm acme-cli`, `yarn acme-cli`) and the `-c` script of `npx` and `pnpm exec`.
- A script nested in more than three `bash -c` levels is not read.
- Built-in rules share these limits.
  They stop the usual forms of a command and guard against honest mistakes; an agent set on getting around them, for example with `eval` or a command built from variables, can.

## Built-in rules

The rules built into `scripts/guard_bash.py`, such as denying `git stash` or asking before a force push, do not depend on the config.
They hold with no config file, with a broken one, and with any `commands.deny`.
Each has a short id, and the id leads the reason the agent sees, for example `[git-stash] Never git stash ...`.
The README lists every id.

Built-in rules use the same splitting and wrapper handling as the patterns above.
They do not match words in order; each reads the options of the program it guards.
For git that means its own options, such as `-C dir`, are skipped and the next word is the subcommand, so `git -C app stash` is a stash and `git log --grep stash` is not.

`git-add-all` reads the pathspecs: `-A`, `--all`, `-u` and `--update` stage the whole tree only when no pathspec narrows them, so `git add -A docs` passes and `git add -u` does not.
A pathspec of `.`, `:/` or `:` takes the whole tree, and so does an exclusion alone (`':!a'`, `':^a'`, `':(exclude)a'`), because git adds the rest of the tree.
`git-stash` passes `git stash list` and `git stash show`, which only read; every other form, and a bare `git stash`, is denied.

`secret-read` and `env-dump` stop a command that prints a value, not one that only checks for a name.
`rg` and `grep` with `-c`, `-q`, `-l` or the long forms (and `-L` for grep; in rg `-L` is `--follow` and prints the lines) print counts, file names or nothing, and `cut -d= -f1` prints the names, so they may read a secret file.
`--json` and `--format` bring the lines back, so a command that has one is stopped.
The value of an option such as `-g` or `-t` is not read as a flag (`rg -gc KEY .env` is denied), and a second `-f` or `-d` of `cut`, or `--complement`, is stopped too.
After `source .env`, an echo or printf of `$?`, `$#`, `$1`, `$status`, `$pipestatus` and the like passes, and one of any other variable is denied.
`env | rg -c '^NAME='` passes, as does any `env` or `printenv` piped straight into an rg or grep that prints only counts, file names or nothing, since the environment never reaches the output.
A multi-line value has lines with no `=`, and `cut -d= -f1` prints those whole; add `-s` to drop them.

`pipe-before-commit` reads the separators between the commands as well: it denies a pipeline (`a | b`) chained with `&&` to a later `git commit` in the same `&&` chain, since the chain reads the status of the pipeline's last command.
A `set ... pipefail` earlier in the line, or a shell started with `-o pipefail` for its `-c` script, makes the line pass; so do a `;` or a newline before the commit, and a pipe into `git commit` itself (`echo msg | git commit -F -`).

A project that must allow what a rule blocks lists the id in `guards.disable`:

```json
{ "guards": { "disable": ["sed-in-place"] } }
```

Only that rule is off; the others and the project's own `commands.deny` rules stay on.

The `secret-read` rule can be turned off like any other, but it should not be.
It is what keeps the values of `.env` files out of the conversation, and a value that reaches the conversation is leaked.
If an agent needs a secret, run the script that loads it instead of printing the file.

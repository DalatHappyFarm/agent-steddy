# Project config

The kit holds the mechanism, and each project holds its own settings.
This file is the seam between them: `.claude/agent-steddy.json` in the project root.
Every hook reads it through `scripts/project_config.py`.
A complete example is in [`examples/acme/.claude/agent-steddy.json`](../examples/acme/.claude/agent-steddy.json).

## Loading

The path is `<project_dir>/.claude/agent-steddy.json`.
`project_dir` is the `CLAUDE_PROJECT_DIR` environment variable.
When that variable is not set, `project_dir` is the current directory.
A missing file gives the defaults.
Invalid JSON gives the defaults and one line on stderr that names the file.
JSON whose top level is not an object gives the same result.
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

- `workingBranch` is the branch that agents work on and merge into.
  `record finish` fast-forwards it.
- `verifyCommand` is the command that proves a change, or `null` when the project has none.
  `record finish` runs it through a shell in the project root.
- `agents.allowed` is a list of agent type patterns.
  Only an agent type that matches a pattern may start.
  The default `["*"]` allows every type, and `[]` allows none.
- `agents.models` maps an agent type pattern to the model that agent must run on, for example `"acme-docs": "haiku"`.
  The agent guard matches the model name as a substring of the model that the call passes, and it ignores case.
  So `haiku` accepts `claude-haiku-4-5`.
- `agents.writeFences` maps an agent type pattern to the list of path prefixes that agent may write, for example `"acme-auditor": ["docs/reviews/"]`.
  An agent type that matches no pattern is not fenced, and an empty list fences an agent out of every write.
  A prefix is relative to the worktree that holds the file.
  So one entry covers the main checkout and every linked worktree of the repo (see [Write fence](#write-fence)).
- `guards.disable` is a list of built-in rule ids (see [Built-in rules](#built-in-rules)) that this project turns off.
  The guard ignores an id that no rule has, so a typo leaves the rule on.
- `handback.agents` is a list of agent type patterns.
  The hook checks the final message of each agent that matches when it stops.
  The default `[]` checks no agent, so a project opts in.
- `handback.required` is a list of `{"id": "<name>", "pattern": "<regular expression>", "hint": "<text>"}` objects: what the final message of a checked agent must contain.
  The default `[]` asks for nothing.
  So the check blocks a checked agent only for a dev port that it left listening (see [Ports left listening](#ports-left-listening)).
  A project can ask for a status, a verification level or a retro line in each hand-back.
  The project lists these items, for example `{"id": "status", "pattern": "\\b(?:PASS|ISSUES|BLOCKED)\\b", "hint": "a status: PASS, ISSUES or BLOCKED"}`, `{"id": "verification", "pattern": "(?i:verif)|\\bL[0-5]\\b", "hint": "the verification level used"}` and `{"id": "retro", "pattern": "(?i:retro)", "hint": "a one line retro (worked / exposed / rule)"}`.
  The templates end each agent file, and the brief, with a block of four lines (`Status`, `Verification`, `Resources` and `Retro`).
  The agent copies the block to the top of its final message and fills it in.
  The words of those lines satisfy these three items.
  So a hand-back that fills in the block passes on the first try.
  A project that sets its own list keeps the block in step with that list.
  Before 0.8.0 the default was those three items.
  A project that relied on the old default lists them now.
  A list in the config replaces the default list.
- `resources.ports` is a list of the TCP ports that must not listen when a checked subagent stops.
  A port is an integer such as `5173`.
  A range is a string `"a-b"`, such as `"5173-5179"`.
  The default `[]` checks nothing.
  It applies to the agent types of `handback.agents`.
  The hook skips an entry that is neither a port nor a range.
- `resources.hint` is what to stop, in a few words, for the message that names the busy ports, for example `"stop the dev server and headless Chrome"`.
  The default `""` adds nothing.
- `commands.deny` is a list of `{"match": "<words>", "reason": "<text>"}` objects.
  The guard always denies a matching command, and the agent sees the reason.
  A rule without a `reason` still denies the command and says which rule matched.
- `commands.askFromSubagent` is a list of `"<words>"` patterns.
  When a subagent runs a matching command, the guard asks the owner to confirm it.
  The main session runs the same command without asking.
  A subagent is a hook input with a non-empty `agent_type`.
- `commands.alwaysAsk` is a list of `"<words>"` patterns.
  A matching command makes the owner confirm it, whoever runs it.
- `resume.folder` is where the [resume notes](#resume-notes) live.
  The value `null` keeps them in the local state.
  A folder relative to the project root (for example `docs/agents/resume`) keeps them in the repo.
  There the project can commit them by path, so that other machines see them.
  The kit refuses an absolute path, or a path with `..`.
- `guided.agents` is a list of agent type patterns.
  The subagents that match get `reminder.text` when they start.
  The default `["*"]` guides every type except the built-in read-only ones.
  See [Guided subagents](#guided-subagents).
- `meter.enabled` set to `false` turns off the [meter](#meter) and the [session description](#session-description).
  The meter runs on each prompt and after each turn that used tools.
  The default is `true`.
- `reminder.enabled` set to `true` turns on the per-prompt reminder of the main session.
  The default is `false`, and the task clock starts in both cases.
  That reminder is the guided main session (see [Gate reminder](#gate-reminder)).
  It does not decide what a subagent gets.
- `reminder.text` is the text of the reminder, and it is also the text that every guided subagent gets.
  The default text lists the seven gates.
  An empty text adds nothing.
- `nudges.premise` set to `false` turns off the [premise nudge](#premise-nudge).
  The hook still logs the command.
- `recall.prompt` set to `true` turns on the lessons that the [prompt hook](#gate-reminder) adds.
  The default is `false`.
  `agent-steddy lessons find` works with the key on or off.
- The `records.*` keys are paths relative to the project root.
  They name the lessons file, the metrics file, the decisions file, the walls file and the guard cases file.
  They also name the folder of the role cards and the folder of the eval cases.
  The command creates the file and its folder when it first writes to the file.
  The command never creates a role card, because `lessons promote` writes into a card that exists.
  To add a card, copy `templates/roles/role-card.md` from the plugin.
- `records.roles` is the folder of the role cards, one `<role>.md` for each role.
  `lessons promote --to <role>` writes into the card of that name.
  `lessons check` reads every card of the folder.
- `records.walls` is the walls file of the project: the rules that every role reads at gate 2.
  `lessons promote --to walls` appends to it, and creates it when it is missing.
- `records.evals` is the folder of the [lesson evals](#lesson-evals), one Markdown file per case.
  Nothing creates the folder: a person or an agent writes the cases.
- `records.guardCases` is the text file of [guard cases](#guard-cases).
  It lists command lines, each with the verdict that the Bash guard must give.
  `agent-steddy guard --cases` reads it.
  Nothing creates it.

## Decisions

A command gets one of three decisions: allow, ask or deny.
Allow means that the hook prints nothing.
Ask means that the owner confirms the command in the permission prompt.
Deny means that the agent sees the reason and the command does not run.
When several rules match, the strictest decision wins.
Within that decision, the first rule in this order wins:

1. built-in deny rules;
2. `commands.deny`;
3. built-in ask rules, which ask in every session;
4. `commands.alwaysAsk`;
5. `commands.askFromSubagent`, for a subagent only.

So a deny beats an ask, and a built-in rule beats a config rule.
This holds for a whole line.
In `make deploy && acme-cli config push`, the half with a deny decision denies the whole line.
This is true even though the other half only asks.
An ask is not a deny: the owner can approve it.

## Patterns

Agent type patterns are `fnmatch` patterns.
`*` matches any run of characters.
`?` matches one character.
`[ab]` matches one of the characters in the set.
So `"acme-*"` matches `acme-web` and `acme-docs`.
The keys of `agents.models` and `agents.writeFences` and the items of `handback.agents` are agent type patterns too.
Matching is case-sensitive on every platform.

## Agent guard

`scripts/guard_agent.py` runs before the tool that starts a subagent (`Agent`, and `Task`, its older name).
It checks the call against the project config.
To deny a call, the hook gives the agent a reason that the agent reads.
To allow a call, the hook says nothing.
The hook runs these checks:

1. The call's `subagent_type` must match a pattern of `agents.allowed`.
   The hook checks a call that names no type as `general-purpose`, the type that Claude Code starts in that case.
2. When the call passes a `model` and a pattern of `agents.models` matches the type, the model must contain that pattern's model name.
   The first matching pattern wins, in the order of the file.
   So put a specific pattern such as `acme-docs` before a wide one such as `acme-*`.
   The hook allows a call that passes no `model`, because the agent file carries its own model.

Everything fails open.
The hook reads a value of the wrong type as the default (`allowed` as a string allows every type).
A pattern whose model is not a string allows the call.
The hook skips an entry of the wrong type inside a list.
Any error inside the hook allows the call.

## Write fence

`scripts/guard_write.py` runs before the file-writing tools (`Write`, `Edit`, `MultiEdit` and `NotebookEdit`).
It reads `agent_type` from the hook input.
Then it looks for the first pattern of `agents.writeFences` that matches, in the order of the file.
A match fences the agent.
The file that it writes must be one of the prefixes of that pattern, or sit below one.
The file is `file_path`, or `notebook_path` for a notebook.
The hook denies anything else, and the reason lists the allowed prefixes and the refused path.

- A prefix matches whole path parts, so `docs/reviews` allows `docs/reviews/a.md` and not `docs/reviews-old/a.md`.
  A trailing slash makes no difference, and a prefix can also be one file.
- A prefix is relative to the git worktree that holds the file.
  So one entry such as `cmd/` covers the main checkout and every linked worktree of the repo.
  A worktree can sit inside the project (`.claude/worktrees/<name>/`, where `isolation: worktree` puts it) or beside it (`../acme-worktrees/<name>/`).
  The hook finds the worktree by walking up from the target to the first folder that has a `.git` entry.
  The target, or its folder, may not exist yet when the write creates it.
  Then the hook reads the `.git` files to check that the worktree belongs to the same repository as the project (the same git common dir).
  It runs no git command.
  When the project root is below the repo root, it keeps its place.
  With the project at `<repo>/app`, the prefix `docs` means `<worktree>/app/docs` in every worktree.
  The hook also still reads a prefix from the project root.
  So an entry that spells out a worktree, such as `.claude/worktrees/x/cmd/`, keeps working.
  The hook allows a write when either reading matches.
  The hook judges a target in another repository, or in none, from the project root only.
  When the target is in a worktree other than the project root, the reason names that worktree.
- The hook resolves the target before the check.
  It applies `..` and follows symlinks, so a link inside a fenced folder cannot lead out of it.
  The hook takes a relative target from the `cwd` of the hook input, as the tool does.
  When the hook input has no `cwd`, the hook takes it from the project root.
- The hook never fences the main session, or an agent type that matches no pattern.
  The hook input has `agent_type` inside a subagent.
  It has `agent_type` also in a main session that starts with `--agent`, and a fence then covers that session too.
- The fence guards the file-writing tools only.
  This hook does not fence a write through the Bash tool (`echo > file`, `tee`, `sed -i`, a script).
  Give a fenced agent no way to write through Bash, or deny those commands with `commands.deny`.

The same fail-open rules as the agent guard apply.
The hook ignores a fence that is not a list.
It skips a prefix that is not a string.
Any error inside the hook allows the write.

## Hand-back check

`scripts/stop_check.py` runs when a subagent is about to stop (the `SubagentStop` event).
It reads `agent_type` and `last_assistant_message`, the final text of the agent, from the hook input.
When the agent type matches a pattern of `handback.agents` and the text lacks a `handback.required` item, the hook blocks the stop.
Then the agent keeps working and reads one line that lists the `hint` of every missing item.
A `hint` falls back to the `id`, then to the `pattern`.

- A `pattern` is a Python regular expression, searched anywhere in the text and case-sensitive.
  A pattern that ignores case starts with `(?i)`, for example `(?i)retro`.
  Inside a pattern, `(?i:...)` limits the flag to a group.
- The check blocks once.
  When the agent stops again after the block, the hook input has `stop_hook_active` set to true.
  Then the hook lets the agent stop, whatever the text says.
  So a hand-back that stays incomplete after one reminder ends the agent anyway.
  The check cannot trap a session.
- The hook does not judge an input with no `last_assistant_message` text, and the agent may stop.
  An empty text lacks every item, so the hook blocks it.
- The hook skips an item that is not an object with a string `pattern`.
  The hook also skips an item whose pattern is not a valid regular expression.
  The hook reads a value of the wrong type as the default.
  Any error inside the hook lets the agent stop.

### Ports left listening

The same hook can check that the agent left no dev server behind.
When `resources.ports` lists ports and the agent type matches `handback.agents`, the hook runs `lsof -nP -iTCP:<ports> -sTCP:LISTEN`.
The `lsof` call has a limit of one second (the hook limit is 5 seconds).
When something listens, the block names the ports and the `resources.hint`.
The block asks the agent to release the ports, or to say in its hand-back why it keeps them.
One block lists the missing hand-back items and the busy ports together.
It blocks once like the rest, so the agent pays one extra turn at most.

- The block ends with `Only your last message reaches the orchestrator, so end it with your full hand-back again, not just the resource note.`
  This text is there because an agent that answers a resource block with one line about the port loses its hand-back.
- The probe sees the machine, not the agent's own processes.
  So a port that the orchestrator or another agent holds counts too.
  In that case the agent says in its hand-back that the port is not its own.
- Without `lsof`, or when it fails or takes longer than the limit, the hook skips the probe.
  The hand-back check then runs alone.

### Guided hand-back

The templates end each agent file, and the brief, with a block of four lines (`Status`, `Verification`, `Resources` and `Retro`).
The agent copies the block to the top of its final message and fills it in.
The default `handback.required` is empty, so no code checks the words of the block.
The block is a frame that helps a weaker model.
A project that wants the stop check to hold a guided subagent to the block lists these items.
The words of the block satisfy them, so a hand-back that fills in the block passes on the first try:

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
The patterns are in `scripts/secret-patterns.txt`, one pattern on each line.
A line has a name and a regular expression.
It can also have a second expression for placeholders that are not secrets (`password`, `changeme`).
They cover the keys and tokens of common services (Anthropic, OpenAI, Stripe, Slack, Google, npm, GitLab, GitHub, AWS, Sentry and more).
The file names every service.
They also cover Postgres URLs with a password, and private key headers.
The patterns are not configurable yet.

When a pattern matches, the agent gets a note.
The note names the pattern and never the value.
It tells the agent not to repeat the secret, and to report the secret to the owner.

- After a command that succeeded, the hook also replaces each secret span with `[REDACTED:<pattern name>]` in the output that Claude reads (`updatedToolOutput`).
  Every other field of the output comes back as received.
- After a failure, Claude Code reads `additionalContext` only.
  So the hook warns, and it cannot replace the text.
- The command has already run when the hook fires.
  The replacement changes only what the agent sees, and telemetry captures the original output (Claude Code hooks reference).
  Rotate a leaked secret in any case.
- This is a safety net after the fact.
  The built-in `secret-read` rule is what keeps secret files out of the conversation in the first place.

The same fail-open rule applies: any internal error prints nothing and the output stays as it was.

After a failed command the [tool timing](#tool-timing) hook can add a note too, the [premise nudge](#premise-nudge).
The two hooks run in parallel, and each prints its own `additionalContext`.
Claude Code gives the agent each `additionalContext` as it is.
See the premise nudge for what the hooks reference says.

## Local state

The kit keeps a little state for each project.
The state is the pending task clock, the tool timing log, the session markers and the resume notes.
Nothing in it goes into a commit.
It lives in the `agent-steddy` folder inside the git common dir, for example `.git/agent-steddy/`, so every worktree of a repo shares it.
The files:

- `pending-task.json` is the task clock, written by the prompt hook and read by `agent-steddy metrics`.
- `tool-times.jsonl` is the tool timing log, one line per Bash command.
- `tool-marks/` holds the start time of each Bash command that has not finished.
- `sessions/` holds one marker per Claude Code session whose hooks run.
  The session id names each marker, and the [hooks live check](#hooks-live-check) reads it.
- `resume/` holds the [resume notes](#resume-notes), one file per branch, unless `resume.folder` puts them in the project.

Outside a git repo the hooks use a folder for each project under `CLAUDE_PLUGIN_DATA`.
When there is no git repo and no `CLAUDE_PLUGIN_DATA`, the hooks keep no state.
The resume notes are the exception.
They live in the git common dir only.
So a project that is not a git repo has no resume notes in the local state.
Claude Code gives `CLAUDE_PLUGIN_DATA` to hook processes and not to commands that the Bash tool runs.
So in a project that is not a git repo the hooks can write the state and the `agent-steddy` command cannot find it.

## Tool timing

`scripts/tool_timing.py` times every Bash command.
It runs three times per command: `pre` before it (`PreToolUse`), and `post` after a success (`PostToolUse`) or `fail` after a failure (`PostToolUseFailure`).
`pre` stores the start time under the tool call id.
It also writes the marker of the session when the marker is missing or differs (the [hooks live check](#hooks-live-check)).
`post` and `fail` append one line to `tool-times.jsonl` and delete the mark:

```json
{"ts": "2026-10-29T17:40:02", "agent": "main", "ms": 2500, "status": "ok", "cmd": "make test", "session_id": "abc123"}
```

- `agent` is the agent type from the hook input, and it is `main` in the main session.
- `session_id` is the session id of the hook input.
  `agent_id` is the id of the subagent that ran the command.
  The main session has no `agent_id`, so its lines have none.
  A line written before these fields existed has neither, and `metrics slow` and the nudge read it as before.
- `ms` is the `duration_ms` that Claude Code reports with the result, when the result has one.
  This value leaves out the time that the owner took to answer a permission prompt.
  When there is no `duration_ms`, `ms` is the time from the mark to the `post` hook.
  The hook does not log a result with neither a duration nor a mark.
- The hook normalizes `cmd` so that equal work groups together in `agent-steddy metrics slow`.
  The hook drops a leading `cd <path> &&`.
  The project root and the working directory become relative paths.
  Temp paths become `<tmp>`.
  The hook removes heredoc bodies.
  The hook replaces secrets with `[REDACTED:<pattern>]`, using the patterns of the [secret output scan](#secret-output-scan).
  Then it cuts the text to 400 characters.
- A denied command or an interrupted command leaves a mark and no line.
  `metrics slow` deletes marks older than a day.
- The hook never blocks, and it exits 0 whatever happens.
  A marker that it cannot write does not lose the timing mark.
  The hook prints nothing except the premise nudge below.

### Premise nudge

A fix cycle has this shape: run, edit, run.
A command that keeps failing through this cycle usually means that the fixes share a wrong premise.
After the `fail` hook logs a failure, it counts how many of the latest runs of that command failed in a row.
The count includes the run that just failed.
From the second failure on, the hook adds one line to what the agent reads:

```text
This command failed <n> times in a row in this session (gates skill: attack the premise).
```

- The hook counts only the runs of the same normalized command.
  `cd x && make test` and `make test` are one command, as in the log.
  The runs must come from the same session and the same agent.
  That means the same `session_id` and the same `agent_id`, or no `agent_id` in the main session.
  Other commands between the runs do not matter.
  The hook does not count a run of another session or agent.
  It does not count a line from before these fields existed either.
- A success of that command ends the streak, and the count starts again at the next failure.
- The nudge speaks from `PREMISE_FAILS` = 2 failures in a row.
  The number is that constant of `scripts/tool_timing.py`, and the code writes it nowhere else.
- The hook reads only the last `TAIL` bytes of the log (256 KB).
  So the cost stays small, however long the log grows.
  The hook does not see a run that is older than that tail, so the count can only come out lower.
- The line holds no text of the command, so it can never repeat a secret.
- The nudge counts failures, not premises.
  Whether the fixes share a premise is the judgment of the agent.
  The [gates skill](../skills/gates/SKILL.md#rules-inside-the-gates) says what to do when they do.
- `nudges.premise` set to `false` turns the nudge off.
  The hook still logs the command.
- The nudge needs a session id.
  The hook logs an input without one and never nudges.

Both the secret scan and the timing hook run on `PostToolUseFailure`, and each may print an `additionalContext`.
The Claude Code hooks reference (checked 2026-10-30) says that matching hooks run in parallel.
It also says: "when several hooks return `additionalContext` for the same event, Claude receives all of the values".
So each hook speaks for itself.
The nudge does not include the note of the scan.
The scan does not include the nudge.
Neither depends on the order in which the hooks finish.

## Hooks live check

Hooks load only when a Claude Code session starts.
A plugin that someone installs, enables or updates inside a running session has no hooks in that session.
The agent in that session still finds the `agent-steddy` command.
It works as if the guards, the meter and the task clock were on.
An agent that learned the cache path of one version also keeps calling that copy after an update.
In that case the hooks run another copy.
So the command checks for both and says so.

**The marker.**
The Bash hook `tool_timing.py pre` runs before every command, including a call of the `agent-steddy` command.
The marker of a session is the file `sessions/<session id>` in the [local state](#local-state).
When that marker is missing, or differs from what the hook would write, the hook writes it:

```json
{"root": "/path/to/agent-steddy", "version": "<version>"}
```

- `root` is `CLAUDE_PLUGIN_ROOT` with its links resolved.
  `version` is the `version` of `<root>/.claude-plugin/plugin.json`, or `unknown` when the hook cannot read that file.
- The `session_id` of the hook input names the file.
  The Bash tool also gives that id to every command as `CLAUDE_CODE_SESSION_ID`.
- The check comes before the write, so a session whose marker is right costs one small read.
  A write prunes the markers older than `MARKER_DAYS` = 30 days.
- The `pre` hook writes the marker, not only the session start.
  So a session whose hooks run has a marker by the time any command runs.
  This holds also for a session that started before the plugin had the check.
- The write never blocks and never fails the hook.
  The hook drops an error in the write.

**The warning.**
A command of `agent-steddy` that has `CLAUDE_CODE_SESSION_ID` and a state folder reads the marker of its session before it runs.
It prints at most one line on stderr.
With no marker, the session's hooks did not run:

```text
agent-steddy: this plugin's hooks did not run in this session, so the guards, the meter and the task clock are off. The plugin was installed, enabled or updated after the session started: start a new Claude Code session in this project.
```

With a marker whose root is not the command's own (compared with links resolved), the hooks run another copy:

```text
agent-steddy: this is version <version> at <path>, but this session's hooks run version <version> at <path>; call `agent-steddy` by name, not through a cache path.
```

- The check never changes the exit code or what a command prints on stdout.
  An error in the check is silent: a marker that the command cannot read gives no warning.
- There is no check without `CLAUDE_CODE_SESSION_ID` (a person in a terminal).
  There is also no check without a state folder (a project that is not a git repo, where the Bash tool has no `CLAUDE_PLUGIN_DATA`).
- `agent-steddy guard` does not check.
  Project scripts and the Check of a lesson eval call it, one call for each case.
  Its verdict comes from the line and the project config, not from the hooks.
  So a `deny` from `guard` shows that a rule holds, not that the hook runs.
  `metrics selftest` shows that the hook runs.
- The marker lives in the state of the project that the session started in.
  So a command that runs in another git repo after a `cd` looks in the state of that repo, finds no marker and warns.
- Sometimes a session starts before the plugin gets an update to a version with this check.
  Its hooks write no marker, so a command of the new version warns that the hooks did not run.
  Start a new session here too.

**The selftest line.**
`metrics selftest` does not print the warning.
It prints `selftest ok`, and then one line on stdout that says the same thing.
Its exit code stays 0 in each case:

```text
hooks live in this session: yes, version <version>
hooks live in this session: no, the plugin was installed, enabled or updated after the session started; start a new Claude Code session in this project
hooks live in this session: not checked (needs a Claude Code session, and a git repo for the project)
hooks live in this session: yes, version <version>, but this command is version <version> at <path>, not the copy at <path> that the hooks run; call `agent-steddy` by name, not through a cache path
```

## Meter

The meter gives the main session facts and no instructions.
Two hooks add its line, and neither can block:

- `scripts/gate_reminder.py` runs when a prompt arrives (`UserPromptSubmit`), and it starts the task clock (see [Task clock](#task-clock)).
- `scripts/turn_meter.py` runs on `PostToolBatch`.
  Claude Code fires this event once after each model turn whose tool calls finished.
  It fires one event for four parallel calls, and one event for each of four sequential turns.
  Its output reaches the model, so the agent sees the numbers while it works, not only at the prompt.
  It prints nothing for a subagent, whose input carries an `agent_id`.
  The meter shows facts of the main thread only.
  It does not touch the task clock.
  It adds no learning loop line and no lessons.
  Those stay with the prompt hook.

With the defaults each prompt, and each turn that used tools, gets one line, the meter, and nothing else:

```text
agent-steddy meter: context <N>k tokens | task <name or auto> <N> min | bash this session: <n> runs, <f> failed | verify: <last run X min ago, passed|failed | not run in this session> | branch <b>, <k> uncommitted files
```

The hook leaves out a part when it is unknown, and it prints no line that has no part.
`meter.enabled` set to `false` turns the line off in both hooks, and with it the [session description](#session-description).
Each part has its own source, and the code is `scripts/meter.py`:

- `context <N>k tokens` is the size of the main thread's context, in thousands of tokens, which the model cannot see by itself.
  When the hook input has `context_window.context_window_size` the part shows the window too, as `context 48k / 1000k tokens`.
  The hook reads the `transcript_path` of its input.
  The number comes from the newest entry of type `assistant` whose `isSidechain` is not true and that has a `message.usage`.
  The number is `input_tokens` + `cache_read_input_tokens` + `cache_creation_input_tokens`.
  The hook skips an entry with no tokens (a synthetic one).
  The hook reads only the last `CONTEXT_TAIL` bytes of the file (1 MB).
  It parses only the lines that name a usage.
  The hook never reads out any message content.
  At the prompt, the number is that of the last turn before the prompt.
  At `PostToolBatch`, the last assistant entry is the turn that has just run, so the number is current.
  The hook leaves out the part on the first prompt of a session.
  It also leaves out the part when the file is missing, or when no entry in the tail has a usage.
- `task <name or auto> <N> min` is the [task clock](#task-clock): the minutes since the pending task started.
  The name shows for a task that `metrics start` named.
  The auto task of the prompt hook shows as `auto`.
  The name is cut to 60 characters.
- `bash this session: <n> runs, <f> failed` counts the rows of the [tool timing log](#tool-timing) that have the `session_id` of the hook input and no `agent_id`.
  Those rows are the commands of the main agent.
  A subagent's commands are its own, and counting them would hide the retry loops of the main agent.
  Without a `session_id`, the hook leaves out this part and the verify part.
  The hook reads only the last `TAIL` bytes of the log (256 KB, the constant of the premise nudge).
  So a very long session shows the count of the rows in that tail.
- `verify: ...` shows only when `verifyCommand` is set.
  It looks in the same rows, from any agent of the session, for the newest row whose command equals the verify command.
  The hook normalizes the verify command in the same way as the log (a leading `cd <path> &&` dropped, relative paths, secrets redacted).
  It says how many minutes ago that run ended and whether it passed or failed, or `not run in this session`.
  `record finish` runs the verify command itself, not through the Bash tool.
  So only a run by a Bash call counts.
  A call with other arguments, such as `--full`, is another command.
- `branch <b>, <k> uncommitted files` comes from one `git status --porcelain -b` call with a limit of `GIT_SECONDS` = 2 seconds.
  The count has one entry for each line of the status, so an untracked folder counts once.
  A detached HEAD shows as `(detached)`.
  Outside a git repo, and when git is slow or fails, the hook leaves out the part.

The prompt hook prints these parts in this order, and nothing when all of them are empty.
The turn hook prints only the meter line:

1. `reminder.text`, only when `reminder.enabled` is on (see [Gate reminder](#gate-reminder)).
2. The meter line, when `meter.enabled` is on.
3. The learning loop line, once, when the reminder or the meter is on.
   The hook adds it when a rule of the lessons file is due for promotion.
   It also adds it when a rule broke after its promotion and has no eval case.
   It reads `Learning loop: <n> rule(s) seen twice and not promoted (<keys>); <n> rule(s) broken after promotion (<keys>); run agent-steddy lessons check.`, with only the parts that apply.
   Each part names at most three keys, then `...`.
   The hook leaves out the line when nothing is due or broken, and when it cannot read the lessons file.
   A rule promoted to a [guard](#lessons-promote) is not broken, since the deny rule is its check.
4. The rules that match the prompt, only when `recall.prompt` is on (see [Gate reminder](#gate-reminder)).

The prompt hook does almost nothing else, since Claude Code discards the context of a `UserPromptSubmit` hook that reaches its timeout.
The hook reads the config, the tail of two files and the names in the eval folder, and it runs one git command.
The turn hook does the same without the eval folder and the lessons.
It runs after every turn, so both hooks read only the tails of their files.
The same fail-open rules apply.
The hook reads a value of the wrong type as the default.
A part that fails leaves out only itself.
Any error leaves the prompt as it was.

### Task clock

The prompt hook starts the task clock that `agent-steddy metrics` reads, whether or not any part is on.
The turn hook never starts it.
When no task is pending, the time of the prompt becomes the start of an auto task named `auto <time>` in `pending-task.json` (see [Local state](#local-state)).
`agent-steddy metrics start` names that task and keeps the prompt time as `prompt_start`.
`metrics log` closes the task and deletes the file.
The hook never replaces a pending task, so a second prompt of the same task keeps the first start.
The one exception is an auto task older than 12 hours.
That task was a prompt that never reached `metrics log`, so the new prompt replaces it.
Sometimes Claude Code opens a turn only to deliver the notification of a background task.
That turn also fires `UserPromptSubmit`, with a prompt that starts with `<task-notification>`.
It gets the parts and starts no clock.
So `prompt_minutes` keeps counting from a prompt that someone typed.

## Session description

`scripts/session_start.py` runs on `SessionStart`, for every source (`startup`, `resume`, `clear`, `compact` and `fork`).
When `meter.enabled` is on it adds a short description of the kit to the context, a few facts and no rule:

```text
The agent-steddy plugin is active in this project. Its hooks deny or ask about some commands, and say why. Each prompt, and each turn that used tools, brings an `agent-steddy meter:` line. It shows the context size, the task time, the Bash runs and failures, the last verify result, the branch and the uncommitted files. `agent-steddy record finish <branch>` runs `<verify command>` and merges the branch without pushing.
```

- The last sentence is there only when `verifyCommand` is set; a command longer than 100 characters is cut and ends with `...`.
- The text names neither the gates skill nor the walls file.
  Claude Code already lists every skill to the model, and the walls come through `CLAUDE.md` (see the [README](../README.md#set-it-up-with-your-agent)).
- The [resume pointer](#resume-notes) comes first, when the branch has a note.
- It needs no git: a project that is not a repo still gets the description.
- `meter.enabled` set to `false` leaves out the description and keeps the pointer.

## Guided subagents

`scripts/subagent_start.py` runs on `SubagentStart`, when a subagent starts.
A weaker model (Sonnet, Haiku) does better with a frame.
So the hook gives each guided subagent `reminder.text`, the seven gates by default, as context before its first prompt.
The main session does not get that text: `reminder.enabled` is the switch of the main session only, and this hook ignores it.

- The hook guides a subagent when its `agent_type` matches a pattern of `guided.agents`.
  The patterns are `fnmatch` patterns, and the default is `["*"]`.
  The name of a plugin's agent is `<plugin>:<name>`.
  `[]` guides none.
- The hook never guides the built-in read-only types, whatever the patterns say: `Explore`, `Plan`, `statusline-setup` and `claude-code-guide`.
  They are the constant `BUILT_IN` in `scripts/subagent_start.py`.
- An empty `reminder.text` adds nothing.
  The hook cuts the text to `LIMIT` = 10,000 characters, which is what Claude Code takes as context from one hook.
- The hook cannot block a subagent, never blocks, and exits 0 whatever happens.
- An agent file can also name the method itself with `skills: [agent-steddy:gates]` in its frontmatter, which Claude Code preloads.
  See the [templates](../templates/README.md#optional-frontmatter).

## Gate reminder

The gate reminder is the guided main session.
It puts the gates in front of the agent on every prompt, for a main model that does better with a frame.
It is off by default, since a strong main model decides the steps itself and gets the meter instead.
Two keys turn it on:

- `reminder.enabled` set to `true` adds `reminder.text` to the context of every prompt, first, before the meter line.
  The default text lists seven gates: intake, recall, shape, act, prove, record and deliver.
  A project can write its own text, for example one that names its own gates document.
  An empty text adds nothing.
  The same text goes to the guided subagents (see [Guided subagents](#guided-subagents)), whatever this key says.
- `recall.prompt` set to `true` adds the rules that match the prompt, last, whether or not the reminder is on.
  It adds a line `Lessons that may apply to this prompt (agent-steddy lessons find; read the whole entry in the lessons file before you lean on one):`, and then the lines of [lessons find](#lessons-find) for at most three rules.
  The hook adds a rule only when the rule shares two search terms or more with the prompt.
  For a prompt of a single term, one shared term is enough.
  So a short prompt such as `continue` adds nothing.
  A turn that only delivers a background task's notification gets no lessons.
  With the key off, the agent pulls the same rules with `agent-steddy lessons find`, which the [lessons skill](../skills/lessons/SKILL.md) tells it to do.

A project that wants the guided main session sets both keys to `true`:

```json
{ "reminder": { "enabled": true }, "recall": { "prompt": true } }
```

## Command line

`bin/agent-steddy` is the command for what a hook cannot do: name a task, write a line to the metrics file, show a report.
Claude Code puts the `bin/` folder of a plugin on the `PATH` of the Bash tool while the plugin is on.
So an agent runs it as a bare `agent-steddy`.
Claude.ai and Cowork do not install a plugin that has a top-level `bin/` folder, so the plugin installs in Claude Code only.
In a Claude Code session, the command also warns on stderr when the hooks of this plugin do not run there.
See the [hooks live check](#hooks-live-check).
The command only dispatches to `scripts/cli.py`, which runs isolated (`python3 -I`) like the hooks.

The Bash tool does not give `CLAUDE_PROJECT_DIR` to the commands it runs.
So the command finds the project itself.
It uses `CLAUDE_PROJECT_DIR` when that is set.
Otherwise it uses the nearest folder, from the working directory up, that has `.claude/agent-steddy.json` or `.git`.
It reads the project config from there, and every path it writes comes from that config.
When the command refuses, it prints the reason on stderr after `agent-steddy: refused:`, and it exits 1.
Some refusals ask the caller for another key, When, target or task name.
These refusals exit 2, the code of a usage error, so a caller can tell them from a failed record.
Exit 2 covers a rule with no key or no When, a bad key and a retired key.
Exit 2 also covers a new key that looks like a recorded rule, or whose closest rule counts as promoted.
Exit 2 also covers a promotion or a retirement that is not allowed.
Exit 2 also covers a `metrics log` of a task that still has its auto name.
Exit 2 also covers a `metrics log` without `--minutes` of a clock that ran more than a working day.
`lessons eval` exits 1 when a case fails or a case file has a problem, so it can run in a verify command or in CI.
`agent-steddy guard "<command line>" [--agent <type>] [--expect deny|ask|allow]` prints the verdict that the Bash guard would give that line.
The verdict is `deny: <reason>`, `ask: <reason>` or `allow`, from the built-in rules and the project config.
`--agent` judges the line as a subagent of that type.
The command exits 0.
With `--expect`, it exits 1 unless the verdict is the expected one.
So a Check of a lesson eval can show that a deny rule stops the recorded failure.
The line is one quoted argument, so the guard of the session that runs `agent-steddy guard` does not read it as a command.
`pause` and `resume` exit 2 as well when there is no branch or repo to work with.
These cases are a detached HEAD and a repo with no commit.
They also include a project that is not a git repo, and a `resume.folder` outside the project.

### Guard cases

`agent-steddy guard --cases [<file>]` runs a list of recorded command lines through the same guard, and checks each against the verdict written beside it.
A project keeps the command lines that its deny and ask rules target.
It runs the command in its verify command.
So a config edit or a plugin update that changes a verdict fails the verify.
The file is `<file>`, a path relative to the working directory.
Without `<file>`, the file is `records.guardCases` (`docs/agents/guard-cases.txt` by default), relative to the project root.

```text
# the project's own deny rule
deny acme-cli config push --yes
# a deploy: the main session runs it, a subagent asks
allow make deploy
ask @acme-web make deploy
```

- A case is one line: `<deny|ask|allow> [@<agent-type>] <command line>`.
  It has the verdict that the guard must give, an optional agent type, and the command line.
  The agent type judges the line as a subagent of that type (the main session without it).
  The command line is as `agent-steddy guard` takes it.
  The command skips a blank line and a line that starts with `#`.
  A `#` later in a line belongs to the command line.
- It prints one line for each case whose verdict differs, `FAIL line <n>: want deny, got allow: <the case after its verdict>`.
  Then it prints `guard cases: <passed> passed, <failed> failed`.
  It exits 1 when any case failed, and 0 when none did.
- It refuses with exit 2, before it runs any case, when the file is missing or unreadable.
  It also refuses a malformed line.
  A malformed line starts with another word than the three verdicts, has a `@` with no agent type, or has no command line.
  The reason names the file and the line number.
- A file with no case passes with `guard cases: 0 passed, 0 failed`.
  So a project that wants to be sure that the command reads the file checks that the summary has a number above zero.

## Metrics

`agent-steddy metrics` measures the work.
It writes to `records.metrics`, a JSON lines file that the project commits.
It keeps the clock of the task in progress in the [local state](#local-state).

| Command | What it does |
| --- | --- |
| `metrics start "<task>" [--force]` | Names the task and starts its clock. It refuses when a named task is already running. So a subagent that reads the gates does not restart the clock of the task that it works for. `--force` replaces the running task. |
| `metrics log --size S\|M\|L --type new\|feedback --verify-first-pass yes\|no [--task T] [--roles a,b] [--agents N] [--minutes N] [--exposed N]` | Appends one line to the metrics file and deletes the clock. `--task` defaults to the name that `start` gave. The command requires `--task` while the task still has its auto name, and it [refuses](#named-rows) without it. `--minutes` replaces the clock. The command requires `--minutes` when the clock ran more than a working day, and it [refuses](#open-clocks) without it. |
| `metrics report [--weeks 8]` | Prints a table per week of tasks. The table shows count, median minutes by size, median prompt minutes, defects found by the owner per task, and the share of first-pass verifications. Below the table, it lists the rows whose minutes are over a working day, as [clocks that may have been left open](#open-clocks). It then prints a table per week of commits by conventional prefix, with the share of fixes as rework. It ends with [verdicts](#verdicts) on the last two weeks that have tasks. |
| `metrics slow [--days 7] [--top 10]` | Prints the Bash commands of the [tool timing](#tool-timing) log grouped by key, by total time and by count. The key of a command line is its heaviest known step, else the chain of its steps. |
| `metrics selftest` | Checks the installed scripts on temporary files and prints `selftest ok`. Then it prints one line on whether the hooks of this plugin run in the session (see the [hooks live check](#hooks-live-check)). |

A line of the metrics file has these fields: `date`, `task`, `type`, `size`, `roles`, `agents`, `minutes`, `prompt_minutes`, `exposed` and `verify_first_pass`.
`type` is `new` for a fresh request, and `feedback` for an owner round on earlier work.
`exposed` is the number of defects that the owner found in work that was already delivered.

There are two clocks, both in local time:

- `minutes` runs from `start` to `log`, which is the work itself.
  When nobody called `start`, it runs from the auto start that the [prompt hook](#task-clock) wrote.
  `log` then needs `--task` to name the row.
- `prompt_minutes` runs from the prompt that began the work to `log`, so it includes the discussion before `start`.
  It starts at the auto start, which `start` keeps as `prompt_start`.
  An auto start that only `log --task` names is still the prompt time.
  It is `null` when there was no auto start, as for a second task of the same prompt (`log` deletes the clock).
  It is also `null` when the auto start is older than 12 hours.
  That auto start was a prompt that never reached `log`, so it is not the prompt of the task that the command logs now.
  A stale auto start also gives a `null` for `minutes`, unless the command gets `--minutes`.
- `log` [refuses](#open-clocks) a clock that ran more than a working day, unless the command gets `--minutes`.
- The weekly table of the report shows medians, because one row from a clock left open would decide a mean.
  `med_min(S/M/L)` is the median of `minutes` for each size.
  `med_prompt_min` is the median of `prompt_minutes` over the lines that have it.
  `exposed/task` is still the mean of the week, and `verify_1st_pass` is its share.

`metrics log` does not need the clock: with `--task` and `--minutes` it works in a project that has no local state.
`start` needs it and refuses without one.
The report skips a line that is not a JSON object with a `date`.

### Named rows

The name of a row says what the agent did, so `metrics log` refuses a row that would carry the placeholder name.
When the pending task still has its auto name (`auto <time>`, from the [prompt hook](#task-clock)), and `--task` is missing or empty, the command refuses.
The command writes nothing, keeps the clock, exits 2 and says:

```text
agent-steddy: refused: the pending task is still named "auto <time>": pass --task "<what was done>" (or name it earlier with `agent-steddy metrics start "<task>"`); nothing was written and the clock is kept
```

Run it again with `--task`, or after `metrics start`, and the same clock logs the row.
A task that `start` named logs without `--task`.
The command accepts `--task` whatever the pending name is.
A project with no clock at all and no `--task` gets the older refusal, `no task: ...`, with exit 1.

### Open clocks

A task clock that stays open over a night or a multi-day session gives a row of thousands of minutes.
One such row is enough to move a whole week.
So `metrics log` refuses a clock that has run more than a working day, while the agent still knows how long it really worked.
A working day is `OPEN_CLOCK_MINUTES` = 480 minutes.
It is a constant at the top of `scripts/metrics.py`, and the refusal and the list below use it by name.
The clock of the row is `minutes`, from `start` or from the auto start.
When `--minutes` is missing and that clock ran more than the working day, the command writes nothing, keeps the clock, exits 2 and says:

```text
agent-steddy: refused: the clock has run <n> minutes, more than a working day (480): it was probably left open over a break. Pass --minutes <active minutes>, your honest estimate of the time spent working on it; nothing was written and the clock is kept
```

Run it again with `--minutes <active minutes>`, and the same clock logs the row with that number.
The command takes a `--minutes` value as it is, whatever the clock says.
`prompt_minutes` still counts from the prompt, so a long discussion before `start` is not an open clock.
A clock of exactly 480 minutes logs; one of 481 does not.

The report lists the rows that are over the same line.
It lists them below the weekly table, for the weeks that the table shows (`--weeks`).
So a person can see an old bad row, or a row from before this check.
The person can correct its number by hand in the metrics file:

```text
Clock left open? Rows with more than 480 minutes (if so, correct the number in the metrics file):
  2026-10-13    6928  fix the build
```

Each line has the date, the minutes and the task.
The report leaves out the list when no row is over the line.

### Verdicts

The medians of the weekly table move from week to week even when nothing changed.
So the report ends with a verdict on the last two weeks that have tasks.
These weeks are among the `--weeks` that the tables show, and they need not be neighbors.
It compares minutes for each size, S, M and L, and the share of tasks whose first verification run passed:

```text
Verdicts, 2026-W43 vs 2026-W44 (rule: ...)
  metric            2026-W43            2026-W44            verdict
  minutes S         median 12 (n=6)     median 9 (n=7)      faster
  minutes M         median 30 (n=3)     median 25 (n=5)     inconclusive
  minutes L         - (n=0)             - (n=0)             inconclusive
  first-pass share  67% (n=9)           80% (n=10)          no measurable difference
```

The header line of the section prints the rule, and it is the whole rule:

1. A week with fewer than 5 tasks of that size makes the verdict inconclusive.
   For minutes, a task counts when it has a number of minutes.
   For the share, every task of the week counts.
2. Otherwise the report compares the two medians.
   When the two medians differ by less than 0.5 x the larger of the two weeks' interquartile ranges, the verdict is no measurable difference.
   The interquartile ranges use `statistics.quantiles` with `n=4`, and its default exclusive method.
   Equal medians are never a difference.
3. Otherwise the verdict is faster or slower for minutes (lower is faster), and better or worse for the share (higher is better).

The two numbers, 5 and 0.5, are the constants `MIN_TASKS` and `IQR_SHARE` at the top of `scripts/metrics.py`.
The code does not write the rule anywhere else.
For the share, each task counts 1 (first pass green) or 0.
The share itself stands where the median stands.
This is because the median of a column of 0 and 1 only says which side of a half the share is on.
The interquartile range of those 0 and 1 values is about 1 when the share lies between a quarter and three quarters.
Outside that band it is 0 or a small fraction (computed for 5, 10, 20 and 40 tasks).
So a share in the middle needs a big move before the report calls it better or worse.
A share near an edge needs a small move.
The verdict says nothing about why the numbers moved.
With 5 or 6 tasks a week, one slow task can still decide it.
Read the verdict next to the table.
A section with fewer than two weeks that have tasks says `needs two weeks with tasks`.

## Records

`agent-steddy record` writes down what a task decided and learned, and ends it.

| Command | What it does |
| --- | --- |
| `record decision "<area>" "<text>"` | Appends `- [area] text` to `records.decisions`. The area is a short tag of letters, digits, spaces and `_ . / -`. The area and the text are one line each. The command creates a missing file with a short header. |
| `record lesson --task T --roles a,b --worked W --exposed E --rule R --key K --when W [--rule R2 --key K2 --when W2] [--from owner\|review] [--new]` | Puts an entry at the top of `records.lessons`, above the older ones. The entry has a heading `## <date> - <task> - roles: a, b`, the lines Worked and Exposed, and a Rule line for each rule with its When line below it. A rule other than `none` takes a key and a When (see [Learning loop](#learning-loop)). The command creates a missing file from a template: a title, the entry format in a code fence, and how a repeated rule moves up. A heading inside a code fence is not an entry. |
| `record finish <branch> [--full] [--no-verify]` | Verifies a branch and merges it into `workingBranch`, and deletes the branch's [resume note](#resume-notes), see below. |

`record finish` is the merge at the end of a task, and it never pushes.
It refuses when the branch does not exist, is the working branch, or does not fast-forward onto it.
It also refuses when the working tree has uncommitted or untracked files.
Then:

1. It checks out the branch, runs `verifyCommand` through a shell in the project root, and goes back to the branch it came from.
   So the proof is of the branch itself.
   `--full` appends ` --full` to the command.
   This is for a verify script that scopes itself to what the branch changed, and checks everything with that flag.
2. When the command fails it merges nothing, keeps the branch, and prints the last 40 lines of the output.
3. When it passes it checks out `workingBranch`, merges the branch with `git merge --ff-only`, and deletes the branch with `git branch -d`.
4. It then deletes the branch's [resume note](#resume-notes) when there is one, and says so.
   A note kept in the repo (`resume.folder`) does not count as an uncommitted file in the clean-tree check, so it never blocks the merge.
   When the project committed that note, the command leaves the deletion uncommitted, and the output says to commit it by path.
   A note that the command cannot delete never undoes the merge.
   The output says that the note was not cleared.

With no `verifyCommand` nothing proves the branch, so the command refuses, unless the call has `--no-verify`.
With a `verifyCommand`, the command refuses `--no-verify`.
A flag does not skip a gate that the project set.
The command runs git itself, not through the Bash tool, so the Bash rules do not see it.
It uses only `switch`, `merge --ff-only` and `branch -d`.

## Resume notes

A task that stops before it is done leaves a resume note.
So the next session carries on from what is on disk, and does not redo the work.
`agent-steddy pause` writes the note, `agent-steddy resume` reads it, and a `SessionStart` hook points at it.
The method for when to pause and how to pick up is in the [gates skill](../skills/gates/SKILL.md#pause-and-pick-up).

There is one note per branch, in the file `<branch with "/" replaced by "__">.md`, so the note of `feat/x` is `feat__x.md`.
Two branch names that map to the same file name (`feat/x` and `feat__x`) share that file.
The kit shows a note only for the branch that its `Branch:` line names, so the other branch sees no note.
The folder is `resume.folder` of the project, else `resume/` in the [local state](#local-state).
The kit never commits the notes in `resume/`, and every worktree of the repo shares them.
The kit does not commit notes that it keeps in the project either.
The project commits them by path when other machines must see them.

| Command | What it does |
| --- | --- |
| `pause --intent I --done D --next N [--open O] [--pitfalls P] [--files a,b]` | Writes the note of the checked out branch and replaces the older note of the branch. `--intent`, `--done` and `--next` are single lines, and the command requires all three. `--done` says what is done and how the agent verified it, with the ladder level. `--open` and `--pitfalls` are single lines, and `--files` is a comma separated list. Each one that the call leaves out reads `none`. It commits nothing. For a note kept in the repo, it says to commit the file by path. |
| `resume [--branch B]` | Prints the note of the branch (the checked out one by default). Then it prints what changed since the note, and a reminder that the note is a claim. |
| `resume [--branch B] --clear` | Deletes the note. A branch with no note is not an error. |

`pause` exits 2, and writes nothing, on a detached HEAD, in a repo with no commit and outside a git repo.
`resume` exits 2 on a detached HEAD without `--branch` and outside a git repo.
An empty or multi-line value exits 1, like the other commands.
A value that holds a secret (the patterns of the [secret output scan](#secret-output-scan)) exits 1 too.
A project can commit and share a note, so `pause` names the pattern, never the value, and writes nothing.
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
- The uncommitted files are the `git status --porcelain` lines, untracked files included.
  The note leaves out the note folder itself when the folder is in the repo.
- `resume` prints the note as written.
  Then it prints `Since the note`: the commits after the note's HEAD (`git log --oneline <head>..<branch>`) and the uncommitted files now.
  Then it prints one closing line.
  The line says that the note is a claim and not evidence.
  It tells the agent to check Done against git, and to run the verify command (`verifyCommand` when set).
  It also tells the agent not to redo what git shows is done.
  When the note's HEAD is not an ancestor of the branch (a rebase or a reset), `resume` says so.
  It does the same when the note's HEAD is not in the repo at all.
  In both cases it names `git log <workingBranch>..<branch>` instead.
  For a branch other than the checked out one (`--branch`), `resume` does not list the uncommitted files, since they belong to the checkout.
- `pause` writes the note, and `resume` reads it.
  A note that someone edited by hand still prints.
  A note with no `HEAD:` line has no `Since the note` list.

`scripts/session_start.py` runs on `SessionStart`, for every source (`startup`, `resume`, `clear`, `compact` and `fork`).
`compact` is the one that matters most, since Claude Code has just summarized the context.
When the checked out branch has a note it adds one line to the context, before the [session description](#session-description): `Resume note for <branch> from <date>: run agent-steddy resume before you start.`
It adds no pointer otherwise, and it calls git only when the note folder holds a note.
It fails open.
An error, a broken config, an unusable `resume.folder`, a detached HEAD and a project that is not a git repo give no pointer.
It exits 0 whatever happens.

## Learning loop

A rule that repeats is worth more than a rule written once, so the kit counts the repeats and writes the promotion.
A rule is only worth anything when it is in front of the agent at the moment it applies.
So each rule also says when it applies.
`lessons find` and the prompt hook fetch the rule by that.
The counting needs a name for each rule: the key.

### Rule lines, keys and When lines

An entry has one Rule line per rule.
Each line has an optional key right after `Rule`, and a When line below it.
It can also have a From line, when the owner or a review found the rule.
The commands write markers at the end of the line:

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
- The When line is `  - When: <text>`, right below the Rule line.
  It is the situation that the rule applies to.
  Write it in the words that an agent would use when the situation comes up.
  A good When line is "about to report that a test run passed from a command whose output went through a pipe".
  Do not write a label such as "exit codes".
  `lessons find` and the prompt hook match on it.
  So a rule with no When line can match only on its own text.
- The From line is `  - From: owner` or `  - From: review`.
  It says that the owner or a review found what the rule is about.
  No From line means that the agent found it.
  `lessons find` names it, since a rule the owner had to give is the one they should not have to give twice.
- The two detail lines may come in any order.
  The first line below a Rule line that is neither of them ends the detail lines.
- A rule of `none` (any case) needs no key and no When.
  The command ignores a key or When that comes with it.
- A line with no key, as in a file from before keys, still parses.
  `lessons check` lists it with a suggested key.
  To migrate the line, add the key to it by hand.
  A line with no When, as in a file from before 0.5.0, still parses too.
  `lessons check` lists the key.
  To migrate the line, add the When line by hand.
- `lessons promote` writes the marker ` [promoted -> <path>]`.
  The path is relative to the project root.
  For a guard, the marker reads ` [promoted -> guard: <pattern>]`.
  A key counts as promoted when any of its Rule lines carries the marker, and a promoted key is never due again.
  `promote` marks every line of the key.
  So someone recorded a line of a promoted key with no marker after the promotion.
  The rule [broke after its promotion](#broken-after-promotion).
- `lessons retire` writes the marker ` [retired]`, or ` [retired -> <key>]` when another rule replaced the rule.
  A key counts as retired when any of its lines carries the marker.
  A retired rule is never due or broken.
  `find` and the prompt hook leave it out, and `record lesson` refuses its key.
- The kit reads the roles of an entry from its heading.
  Use the name of the role card: `web` for `docs/agents/roles/web.md`.
- The newest entry of a key is the one with the latest date, and the one higher in the file when the dates are equal.

### Recording a rule

`record lesson` with a rule other than `none` and no `--key` writes nothing and exits 2.
It prints the closest recorded rules, up to five, each as `<key> (seen <n> times): <newest rule text>`.
Then it prints `re-run with --key <existing> if it is the same rule, or --key <new-slug> if it is new`.
With no keyed rule recorded yet it says so and asks for a new slug.
The ranking is the mean of two numbers from 0 to 1 for the rule texts.
The numbers are the `difflib` ratio of their words, and the share of words that they have in common.
The best score of the key's entries counts, and ties go by key.
It is a rough aid for choosing, not a decision.

`--rule`, `--key` and `--when` repeat, one of each per rule and in the same order, so one task can keep several rules.
A count that differs exits 2 and writes nothing.
A key that appears twice does the same.
A rule of `none` stands alone.
`--from owner` or `--from review` writes a From line under every rule of the entry.

Two more refusals keep a repeat from hiding under a new name, both exit 2 and write nothing:

- A retired key: `<key> is retired by <other>; record the rule under <other>`.
- A new key, one that is not in the file yet, unless the call has `--new`.
  The command compares the rule and its When line with every recorded key that is not retired.
  A key scores as its best entry, a rule text with its When line.
  This ranking is not the one above.
  Both texts become sets of search terms: the words of `lessons find` with function words dropped and a crude stem.
  The score is their cosine, from 0 to 1.
  The cosine is the number of terms that the two sets share, over the square root of the product of the two set sizes.
  A rule that shares no term is not close, so it is never listed.
  The command refuses the key when the closest rule scores `NEAR` or more, 0.38.
  For a promoted closest rule, it refuses the key at `PROMOTED_NEAR` or more, 0.30.
  Both are constants in `scripts/lessons.py`, not config keys.
  Five real lessons files calibrate `NEAR`.
  Six pairs of one rule recorded under two keys scored 0.39 to 0.59.
  Only six of the other 19,700 pairs of keys scored 0.38 or more.
  In a replay in date order, the command would have refused 2 of 199 new keys.
  `PROMOTED_NEAR` sits 0.05 below the score of a real promoted rule that broke again and that someone recorded under a new key.
  That score was 0.35 at its weakest.
  With `PROMOTED_NEAR`, a replay in date order would have refused 5 of the 199 new keys by either line.
  It would have refused 35 if any score counted.
  The refusal lists the three closest rules, each as `<key> (seen <n> times, promoted -> <path>): <newest rule text>`.
  The promoted part shows only for a promoted rule.
  Then the refusal says to re-run with `--key <existing>` when it is the same rule, or with `--new` when it is a different one.
  For a promoted closest rule, the refusal says so and names its target.
  For the same failure, the way on is `--key <promoted key>`, a break after its promotion.
  The line is lower for a promoted rule.
  A promoted rule that breaks again is the repeat that people most need to see.
  A refusal at any score would fire so often that `--new` would become a reflex.
  Two rules that share only a sentence frame ("about to run X, before Y") score low.
  Two rules that share their situation and most of their words score high.
  The measure is lexical, so a rule that says the same thing in other words, in another situation, still passes under a new key.

After writing with a key, the command counts the entries that carry it.
At two or more entries, and when the key is not promoted, the command prints `<key> is now seen <n> times`.
It also prints the command `agent-steddy lessons promote <key> --to <role>`, with the role that the headings of those entries name most often.
It prints the roles with their counts.
It ends with a line that says a rule about safety, data or money goes `--to walls` instead.
For a promoted key, it prints `<key> is seen again after its promotion to <path> (<n> times in all)`.
It also prints the two lines of [Broken after promotion](#broken-after-promotion).
The threshold is the constant 2 in `scripts/lessons.py`; it is not a config key.

### Broken after promotion

A promoted rule recorded again broke after its promotion.
The method says that such a rule needs a check that a machine runs, not another note.
It also says that the check counts as enforced only after it failed on the recorded error.
So the kit keeps the rule on the list until it has a [lesson eval](#lesson-evals) case.
A case is a file in `records.evals` with `- Key: <key>`.
It usually has a Check command that runs the check on the recorded failure.
Until then `record lesson` prints the notice, the prompt hook names the key, and `lessons check` lists it.
A rule promoted to a guard (see [lessons promote](#lessons-promote)) is the exception.
The deny rule is the machine check, so recording the rule again does not list it as broken.
The notice then says that the repeat took a form of the command that the pattern does not match.
It tells the agent to widen the pattern, and to add the form to the guard cases file.

### lessons check

| Command | What it does |
| --- | --- |
| `lessons check` | Prints five sections and exits 0, a report and not a gate. Each section says `none` when it is empty. |
| `lessons check --quiet` | Prints the one line that the prompt hook adds, and nothing when no rule is due or broken. |

1. Due: every key seen twice or more and not promoted or retired, with its dates, its tasks, its roles and the promote command.
2. Broken after promotion: every promoted key recorded again since its promotion, with no eval case.
   It shows the target, the dates and tasks of the new lines, and what to add.
3. No When: every keyed rule that is not retired and has no When line on any of its lines.
   It shows the entry to add the line to.
4. Unkeyed: every Rule line with no key and a rule other than `none`.
   It shows a suggested key: the first four words that are not common function words, joined by hyphens.
   It also shows the pairs of those lines whose rule texts look alike (the same score as above, from 0.45), at most ten.
5. Cards to prune: each card of `records.roles` whose `## Pitfalls` section has more than 12 bullets.
   It also shows the pairs of pitfalls in one card that look alike, at most ten for each card.
   Only the first line of a top-level bullet counts.
   The comparison leaves out a `(lessons: ...)` note.
   A placeholder bullet (`None recorded yet ...` or one in angle brackets) is not a pitfall.

### lessons find

`lessons find "<query>" [--top 5]` prints the recorded rules that fit a task, best first, two lines each:

```text
commit-by-path (seen 2 times, promoted -> docs/agents/roles/web.md, from the owner): commit by path, never git add all
  when: about to stage and commit files while other agents work in the same tree
```

- Each key that is not retired is one document: the words of the key, every rule text and every When line of its entries.
- The kit cuts the query and the documents into search terms.
  A term is a word in any script (Vietnamese keeps its letters), in lower case.
  The kit drops common function words.
  It also applies a crude stem that drops `-ing`, `-ed` and a plural `-s`.
- The score is BM25 with `K1` 1.5 and `B` 0.75, constants in `scripts/lessons.py`.
  The command lists only keys that share a term with the query.
  Ties go by key.
- With no match it says so and suggests the words of the situation, such as the command, the file or the step.

Gate 2 runs it with the goal and the plan in a sentence.
The brief template has the orchestrator run it for each unit.
The prompt hook runs it on the prompt when `recall.prompt` is on (see [Gate reminder](#gate-reminder)).
The [lessons skill](../skills/lessons/SKILL.md) tells the agent to run it before a change that is not trivial, after a failure and after a correction.
It reads only the lessons file, so it is as good as the When lines.
Write the When lines in the words of the moment when the rule applies.

### lessons promote

`lessons promote <key> --to <role|walls> [--text "<final wording>"] [--force]` moves a rule up, and `lessons promote <key> --to guard --pattern "<command pattern>" [--text "<reason>"] [--force]` turns it into a guard:

1. `--to <role>` appends `- <text> (lessons: <date>, <date>)` as the last bullet of the `## Pitfalls` section of the card `<records.roles>/<role>.md`.
   The command adds the section at the end when the card has none.
   It replaces a placeholder bullet of the section.
   The card must exist, or the command exits 2 with a hint to copy `templates/roles/role-card.md` from the plugin.
2. `--to walls` appends the same bullet to `records.walls`, and creates it with a short header when it is missing.
3. The text is `--text`, else the rule text of the newest entry of the key.
   The dates are those of every entry of the key, oldest first.
4. Every Rule line of the key then gets ` [promoted -> <path of the card or the walls file>]`, and the command prints what it wrote and where.

A hook enforces a rule that keeps repeating better than text does, so `--to guard` writes three things:

1. The pattern, as `{"match": "<pattern>", "reason": "Recorded rule <key>: <text>"}`, at the end of `commands.deny` in `.claude/agent-steddy.json`.
   The command creates a missing file with only that key.
   The other keys of an existing file stay.
   The command writes the file again with two space indents, since JSON keeps no layout.
2. The line `deny <pattern>` at the end of the guard cases file (`records.guardCases`).
   The command creates the file with a one line header comment when it is missing.
   So `agent-steddy guard --cases` keeps the rule honest.
3. The marker ` [promoted -> guard: <pattern>]` on every Rule line of the key.

A pattern is the program and the words after it, as in [Command matching](#command-matching), such as `acme-cli config push`.
Before it writes anything, the command asks the Bash guard about the pattern as a command line, with the new rule added.
It refuses unless the verdict is deny.
When a rule or a case is already in the file, the command adds nothing a second time, and the output says so.

Each refusal exits 2 and writes nothing.
The command refuses an unknown key, and a key seen less than twice (unless `--force`).
It also refuses a key that is already promoted or retired.
It refuses a role with no card, and a name that is not a file name.
It refuses a text that is empty, on more than one line or holds a marker.
With `--to guard`, it also refuses a missing `--pattern`, and `--pattern` with any other target.
It refuses a pattern that is empty, on more than one line, that starts with `@` or `#`, or holds `]` or a marker.
It refuses a pattern that the guard does not deny.
It refuses a config file that cannot be read, is not valid JSON, or is not an object.
It also refuses a config file that has a `commands` or `commands.deny` of another type.
It never overwrites any of these files.
`--force` lifts only the count.
It reads the lessons file and the targets, writes the targets, and then writes the lessons file.
Two agents that promote at the same moment could lose a change.

### lessons retire

`lessons retire <key> [--by <key>]` marks a rule that no longer holds.
Every Rule line of the key gets ` [retired]`, or ` [retired -> <key>]` when `--by` names the rule that replaced it.
A refusal exits 2 and writes nothing.
It refuses an unknown or retired key.
It also refuses a `--by` that names the key itself, an unknown key or a retired key.
A promoted rule keeps its bullet in the role card or the walls file.
The command says where, since editing that bullet is a judgment.

### Lesson evals

A lesson eval is a stored case that shows a recorded rule still holds.
`lessons eval` runs the cases after a plugin update, a model change or a change to the role cards.
A project can add `lessons eval` to its verify command.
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

- `Key` is the rule's key in the lessons file.
  `Kind` is `seen` for the failure that the lessons recorded, or `new` for a task that the agent has not met.
  So a pass shows that the rule generalized, and not only that the agent remembered it.
  Keep one of each for a promoted rule.
- A case has a `Check`, or a `## Prompt` and a `## Criteria` section, or both.
  The command reads the fields from the bullets before the first `## ` heading.
- A `Check` is a shell command that runs in the project root with a 600 second limit.
  Exit 0 means that the rule held.
  A failure prints its exit code and the last ten lines of its output.
  The `bin/` folder of the kit comes first on its `PATH`.
  So `agent-steddy` in a Check is the kit that runs the eval, in a Claude Code session or not.
  For a rule that a deny rule, a hook or a test enforces, the Check runs that check on the recorded failure.
  An example is `- Check: agent-steddy guard "pnpm vitest run | tail -20 && git commit -m x -- a.ts" --expect deny`.
- A case with no Check shows as `REVIEW` and does not fail the run, unless the command has `--judge`.
  With `--judge`, `claude -p` writes an answer to the prompt.
  It gets the project's walls file and the lessons that `lessons find` returns for the prompt.
  A second `claude -p` judges the answer against the criteria.
  It replies `PASS` or `FAIL` with one line of reason.
  The answer uses what recall would give a real agent.
  So a case fails when recall does not find the rule, and when the answer does not apply it.
  The answering call starts with one line that says it has no tools and must write the deliverable itself.
  The line does not tell the model to apply the lessons.
  A judged verdict is one sample of a model.
  Run a `FAIL` again, and read the answer before you act on it.
  Read the reason line of a `PASS` too.
- `--model <model>` sets the model that answers, to compare models.
  The judge stays on the default model of Claude Code.
  Both calls run in an empty temporary folder with no tools, no saved session and no settings (`--tools "" --no-session-persistence --setting-sources "" --strict-mcp-config`).
  So no project hook fires and no task clock starts.
  Each call costs tokens, which is why judging is a flag.
- `--bare`, with `--judge`, answers without the walls file and the lessons, and says so in the summary.
  Run it once on a new case.
  A case that passes bare does not show that the lesson works.
  The model gets it right on its own in a short clean prompt.
  Keep the case as a guard against a regression.
  Give the rule a machine check when the failure came from a long session.
- `--key <key>` runs the cases of one key.
- The report has a line per case (`PASS`, `FAIL`, `REVIEW` or `BAD` for a case file with a problem).
  Then it has a summary by kind: `seen: <passed> of <ran> passed; new: ...`.
  It exits 1 when a case failed or a case file has a problem.

## Command matching

A command pattern is a few words, such as `"acme-cli config push"`.
It matches a simple command when the program's basename equals the first pattern word.
The command's positional words are the words that do not start with `-`, after the program.
The remaining pattern words must appear in order among the positional words.
Other words may sit between them.
So `acme-cli --debug config push --yes`, `acme-cli --workdir app config push` and `/usr/local/bin/acme-cli config push` match, and `acme-cli config list` does not.
The guard splits a line into simple commands at `;`, `&&`, `||`, `|`, `&`, newlines, backticks and `$(`.
So `cd app && acme-cli config push` matches too.
Quoted text is never a command, so `echo "acme-cli config push"` does not match.
The guard skips heredoc bodies and comments.

The guard looks through wrappers, at the start of a simple command and in any order:

- leading `NAME=value` assignments;
- `env`, `sudo`, `command`, `nohup`, `time`, `nice` and `exec`, with their options (`env -i FOO=1`, `sudo -u root`, `nice -n 10`) and, for `env` and `sudo`, assignments;
- the package runners `npx` and `bunx`, and `exec` and `dlx` of `npm`, `pnpm` and `yarn`, with their options (`npx --yes`, `pnpm --filter web exec`, `npm exec -w app --`).
  The guard drops a version after the package, so `npx acme-cli@2 config push` runs `acme-cli config push`;
- the shell keywords `!`, `{`, `if`, `then`, `elif`, `else`, `while`, `until` and `do`.

The guard checks the script of `bash -c`, `sh -c` and `zsh -c` (also `-lc` and similar option clusters) as its own command line.
It does this up to three levels deep.
So `sudo -u root env FOO=1 acme-cli config push`, `pnpm exec acme-cli config push` and `bash -lc "cd app && acme-cli config push"` all match the pattern above.
The guard unwraps a pattern in the same way, so `"npx acme-cli config push"` is the same pattern as `"acme-cli config push"`.
A wrapper word further along does not count: `echo sudo acme-cli config push` does not match.

Limits to know:

- A pattern can match too much: `cli config push` also matches `cli config list push`, because the words only have to appear in order.
  Write the pattern with the fewest words that name the command.
- The guard does not look through commands that run other commands: `xargs`, `find -exec`, `eval`, `watch` and shell scripts that run by path.
  It does not look through a `$(...)` inside double quotes.
  It does not look through package scripts (`npm run deploy`).
  It does not look through a tool that runs by name through the manager (`pnpm acme-cli`, `yarn acme-cli`).
  It does not look through the `-c` script of `npx` and `pnpm exec`.
- The guard does not read a script that nests in more than three `bash -c` levels.
- Built-in rules share these limits.
  They stop the usual forms of a command, and they guard against honest mistakes.
  An agent that is set on getting around them can do so, for example with `eval` or a command built from variables.

## Built-in rules

The rules built into `scripts/guard_bash.py`, such as denying `git stash` or asking before a force push, do not depend on the config.
They hold with no config file, with a broken one, and with any `commands.deny`.
Each has a short id, and the id leads the reason the agent sees, for example `[git-stash] Never git stash ...`.
The README lists every id.

Built-in rules use the same splitting and wrapper handling as the patterns above.
They do not match words in order.
Each rule reads the options of the program that it guards.
For git, the rule skips its own options, such as `-C dir`, and the next word is the subcommand.
So `git -C app stash` is a stash, and `git log --grep stash` is not.

`git-add-all` reads the pathspecs.
`-A`, `--all`, `-u` and `--update` stage the whole tree only when no pathspec narrows them.
So `git add -A docs` passes, and `git add -u` does not.
A pathspec of `.`, `:/` or `:` takes the whole tree.
An exclusion alone (`':!a'`, `':^a'`, `':(exclude)a'`) does the same, because git adds the rest of the tree.
`git-stash` passes `git stash list` and `git stash show`, which only read.
It denies every other form, and a bare `git stash`.

`secret-read` and `env-dump` deny a command that prints a value, not one that only checks for a name.
`rg` and `grep` with `-c`, `-q`, `-l` or the long forms print counts, file names or nothing.
The same is true of `-L` for grep.
In rg, `-L` is `--follow`, and it prints the lines.
`cut -d= -f1` prints the names.
So the rules let these commands read a secret file.
`--json` and `--format` bring the lines back, so the rule denies a command that has one.
The rule does not read the value of an option such as `-g` or `-t` as a flag (it denies `rg -gc KEY .env`).
It also denies a second `-f` or `-d` of `cut`, or `--complement`.
After `source .env`, an echo or printf of `$?`, `$#`, `$1`, `$status`, `$pipestatus` and the like passes.
The rule denies an echo or printf of any other variable.
`env | rg -c '^NAME='` passes.
So does any `env` or `printenv` that a pipe feeds straight into an rg or grep that prints only counts, file names or nothing.
The environment never reaches the output in these cases.
A multi-line value has lines with no `=`, and `cut -d= -f1` prints those lines whole.
Add `-s` to drop them.

`pipe-before-commit` reads the separators between the commands as well.
It denies a pipeline (`a | b`) that `&&` chains to a later `git commit` in the same `&&` chain.
The reason is that the chain reads the status of the last command of the pipeline.
A `set ... pipefail` earlier in the line makes the line pass.
So does a shell that starts with `-o pipefail` for its `-c` script.
A `;` or a newline before the commit also makes the line pass.
A pipe into `git commit` itself (`echo msg | git commit -F -`) does too.

A project that must allow what a rule denies lists the id in `guards.disable`:

```json
{ "guards": { "disable": ["sed-in-place"] } }
```

Only that rule is off.
The others and the project's own `commands.deny` rules stay on.

A project can turn off the `secret-read` rule like any other, but it should not.
The rule keeps the values of `.env` files out of the conversation.
A value that reaches the conversation has leaked.
If an agent needs a secret, run the script that loads it instead of printing the file.

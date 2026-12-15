# Templates

These files are for a project that adopts the kit.
The plugin loads nothing from `templates/`.
Copy the files into the project, and replace every placeholder in angle brackets.
The copied files hold no links, because a link in a copy would not resolve.

## What is here

| File | Copy it to | What it is |
| --- | --- | --- |
| `agents/implementer.md` | `.claude/agents/` | A subagent for one area of the project, with its scope and the rules every agent follows. |
| `agents/auditor.md` | `.claude/agents/` | A read-only reviewer that writes its report under one folder. |
| `agents/verifier.md` | `.claude/agents/` | A runtime checker at ladder levels L2 to L5 that edits tests and end-to-end flows only. |
| `agents/docs-writer.md` | `.claude/agents/` | A documentation agent that runs on a small model; the first agent to consider folding into the main session, see [Fold or keep](#fold-or-keep). |
| `roles/role-card.md` | `docs/agents/roles/` | The empty shape of a role card, with a `Principles:` line for the engineering principles the role applies. |
| `roles/orchestrator.md` | `docs/agents/roles/` | A filled orchestrator card: how the main session splits, briefs and checks the work. |
| `brief.md` | `docs/agents/` | The brief that every subagent prompt starts from; it ends with the hand-back block. |

## Adopt them

The [example project](../examples/acme/README.md) shows the agents, the role cards and the config filled in for a made-up company.

1. Install the plugin, or load it for one session with `claude --plugin-dir <path>`.
2. Copy the agent files into `.claude/agents/`, and replace `<project>`, `<area>`, `<paths>` and the test paths in each one.
   Rename an agent for each area the project has, and delete the template note at the top of `docs-writer.md`.
3. Copy the two role files into `docs/agents/roles/`, and write one card for each role the agents play.
4. Copy `brief.md` into `docs/agents/`.
5. Write `.claude/agent-steddy.json`.
   [docs/config.md](../docs/config.md) lists every key, and the [example config](../examples/acme/.claude/agent-steddy.json) is a full file.
   For these agents the keys are:
   - `agents.allowed`, a pattern for the agent names, such as `"<project>-*"`;
   - `agents.models`, the model each agent type must run on, such as `"<project>-docs": "haiku"`;
   - `agents.writeFences`, the paths each fenced agent may write, such as `"<project>-auditor": ["docs/reviews/"]`;
   - `handback.agents`, the same patterns as `agents.allowed`, so that the stop check covers every hand-back;
   - `resources.ports` and `resources.hint`, the dev ports that an agent must release when it stops (for example `[5173, "9220-9229"]`) and what to stop.
     Then no dev server keeps running;
   - `commands.askFromSubagent`, the deploy and publish commands that a subagent must ask the owner about.
6. Run `agent-steddy metrics selftest` in the project.
   It prints `selftest ok` when the installed scripts work, and a line on whether the hooks run in this session.
   Start a new Claude Code session after you commit: hooks load only when a session starts.

## Optional frontmatter

An agent file can carry two more keys of Claude Code, which the templates leave out:

- `skills: [agent-steddy:gates]` makes Claude Code load the gates skill into the agent at its start.
  Then the agent has the seven gates and the walls as its own method.
  The kit's `SubagentStart` hook already gives a guided agent the gates as context.
  Use `skills:` when you want the whole skill, not the short text.
- `memory: project` (or `user`, or `local`) gives the agent a memory folder that persists between its runs.
  The kit does not read it, so the lessons file stays the record that the team shares.

Both keys go in the frontmatter at the top of the agent file, next to `name` and `model`.

## Fold or keep

The main session is the loop.
Make an agent file only when its role earns a subagent.
A role earns a subagent when it reads far more than it hands back.
A role also earns one when its work must be independent of the author, or when it runs in parallel with other units.
See Roles in the [gates skill](../skills/gates/SKILL.md#roles).
The docs writer is the first one to consider folding.
Most documentation work writes down what the main session already knows, so a subagent adds a hand-off and nothing else.
The trade-off is cost.
The docs writer runs on a small model.
Folding it moves its reads onto the main session's model, which can cost more tokens than it saves.
Before you fold it, measure the tokens and the minutes of a few real docs tasks with and without the subagent.
A role that reads a lot and hands back a little keeps its agent.

## The hand-back block

Each agent file and the brief end with the same four lines: `Status`, `Verification`, `Resources` and `Retro`.
The agent copies them to the top of its final message and fills them in.
A hand-back that the stop check blocks costs the agent an extra turn.
So the block passes the check on the first try: each line carries the words of the item that it stands for.
This holds for the three guided items of `handback.required`, and for the example config, which adds a `resources` item.
The default `handback.required` is empty, so a project that wants those items checked lists them (see Guided hand-back in the config reference).
When your `handback.required` asks for something else, add a line for it to the block in every agent file and in the brief.
Use the words that its pattern looks for.

## Keep the copies in step

Each agent file repeats the walls, because a subagent does not see the main conversation.
When a wall changes, change it in the gates skill and in every agent file.
The hand-back block is the same in every agent file and in the brief.

## Limits

- The write fence covers `Write`, `Edit`, `MultiEdit` and `NotebookEdit`, but not a write through the Bash tool.
  The auditor's prompt forbids writing through Bash, and `commands.deny` can block the commands that would do it.
- The templates do not use the frontmatter `hooks` field, because a plugin's agents ignore it.
  So the fence lives in `agents.writeFences`, and the kit's own hook enforces it.
- `disallowedTools` removes `Edit`, `MultiEdit` and `NotebookEdit` from the auditor; `Write` stays, so that it can write its report, and the fence limits where.
- The agent files set the model, and `agents.models` checks any `model` that a call passes, so the two must agree.

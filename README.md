# agent-steddy

A Claude Code plugin that keeps your AI coding agents safe, gives them the facts of their work, and helps them learn from their mistakes.

<!-- diagram source: docs/diagrams/architecture.json -->
![agent-steddy in a Claude Code session.
You give a task and get a report.
The main session gets facts.
It gets a short description at the start, the meter line on each prompt and turn, and the lessons skill when it fits.
A subagent gets a frame.
The agent guard checks it, and the start hook gives it the seven gates.
The write fence keeps it in its paths, and the stop check looks at its ports.
The walls deny or ask about risky commands.
At the end, record finish runs the verify command and merges the branch without pushing.
Lessons and records stay in docs/agents, and the local state stays in .git/agent-steddy.](docs/diagrams/architecture.svg)

> Status: version 0.8.0, early.
> Claude Code only; it needs `python3` 3.9 or later and `git`.

## Why

Agents that share a repo stash or reset each other's work, and they call a test green from the wrong exit code.
They also repeat mistakes that you already corrected.
A line in a prompt does not stop that; a hook and a record do.

A strong model does not need a script for each task, and a script holds it back.
A weaker model does better with one.
So the kit sets walls and gives facts, and it frames only the agents that need a frame.

## What it adds

- **Walls.** Hooks check every command before it runs, in the main agent and in subagents.
  The hooks block or ask you about `git stash`, `git add -A`, reading `.env`, a test piped into `tail` before a commit, and the deploy commands you list.
  The hooks also scan the output for secrets, and `agent-steddy record finish` runs your verify command before it merges.
- **Facts for the main session.** Each prompt, and each turn that used tools, gets one `agent-steddy meter:` line.
  The line shows the context size, the task time, the Bash runs and failures, the last verify result, the branch and the uncommitted files.
  At the start of a session the agent gets a short description of the kit, and a note when the branch has a paused task.
  No rule and no step comes with them.
- **Guided subagents.** A subagent gets the seven gates as context when it starts, so a weaker model has a frame.
  A hand-back check looks at facts only: the dev ports that the agent must release, and the items you list.
- **Memory.** After each task the agent writes a short retro.
  Each rule says when it applies, and the agent pulls the rules that fit with `agent-steddy lessons find`; the lessons skill says when to do it.
  A rule that repeats moves into a role card, the project's walls or a guard that blocks the command.
  If a rule breaks after that, the kit flags it until it has a check.

## How it works

Two halves: hooks that act on their own, and a method for the agents that need one.

**On their own, the hooks:**

1. **Session start.** If the branch has a resume note from a paused task, the hook tells the agent to read it first.
   The hook also gives the agent a short description of the kit.
2. **Every prompt, and every turn that used tools.** The main agent gets the meter line.
   The prompt also starts a task clock.
   A main session can opt in to the seven gates and the recalled lessons with `reminder.enabled` and `recall.prompt`.
3. **Every Bash command.** Hooks check it before it runs (they deny it, or send it to you), time it, and strip secrets from its output.
   When the same command fails twice in a row, the agent gets that fact and a pointer to the rule "attack the premise".
4. **Every subagent.** It must be an allowed type on its set model, and it starts with the seven gates in its context.
   The built-in read-only types (`Explore`, `Plan`) start without them.
   When your config sets them, it writes only inside its fence, and it must have released the dev ports you list.
   Its hand-back carries the items you list, if any.

**The method, for guided agents and for briefs:**
The [gates skill](skills/gates/SKILL.md) is the playbook.
A guided subagent works through the seven gates, and the brief for it follows them.
The main session does not have to; a strong model picks its own steps, and the walls still hold.

| Gate | What the agent does |
| --- | --- |
| 1&nbsp;Intake | Restates the goal, sizes the task (S, M or L), asks what is unclear. |
| 2&nbsp;Recall | Reads the walls and role cards, and runs `agent-steddy lessons find "<goal and plan>"`. |
| 3&nbsp;Shape | Picks the roles, splits the work, writes down what done means. |
| 4&nbsp;Act | Makes the smallest correct change while the hooks guard each step. |
| 5&nbsp;Prove | Shows evidence: test output, screenshots it looked at, numbers from code; a bug is reproduced before it is fixed. |
| 6&nbsp;Record | Logs decisions, a retro with a rule and its When line, and a metrics line. |
| 7&nbsp;Deliver | `agent-steddy record finish <branch>` runs your verify command on the branch and merges it, never pushing; then a short report. |

An agent file can load the method itself: add `skills: [agent-steddy:gates]` to its frontmatter (see the [templates](templates/README.md#optional-frontmatter)).

## Workflow

**One task.**
You send a prompt.
The agent gets the meter line, works the way its model works best, and the hooks stop what would break shared work.
A subagent that it starts gets the seven gates.
The task ends with the change merged on your working branch and a report: what changed, the evidence, what is left, what you must do.
You review and push.

**A task that stops halfway.**
`agent-steddy pause` writes a resume note.
The session start hook points the next session at the note, and the agent carries on from there.

**Over weeks, the learning loop.**

1. A mistake becomes a rule with a key and a When line, the situation it applies to.
2. The rule comes back when that situation does.
   The agent pulls it with `agent-steddy lessons find`, as the lessons skill says, or the prompt hook adds it when `recall.prompt` is on.
3. Seen twice, it moves into a role card or the project's walls with `agent-steddy lessons promote`, or into a deny rule of the Bash guard with `--to guard --pattern "<command>"`.
4. If the rule breaks again after that, it needs a check that a machine runs.
   The check is a test, or a deny rule that `agent-steddy guard "<the bad command>" --expect deny` proves.
   The agent keeps the check as an eval case, and `agent-steddy lessons eval` reruns it after a plugin or model change.
   The command lines of a deny rule also go into the guard cases file.
   `agent-steddy guard --cases` reruns that file in the verify command.
5. `agent-steddy lessons retire` retires a rule that no longer holds.

**What you do.**
Give tasks, answer the questions the agent asks, review the report, push.
Once a week, read `agent-steddy lessons check` and `agent-steddy metrics report`.

**Where things live.**
You commit `.claude/agent-steddy.json` and `docs/agents/` (lessons, decisions, metrics, walls, role cards, eval cases), and your team shares them.
`.git/agent-steddy/` (the task clock, command timings, resume notes, session markers) stays on your machine.

## Upgrade from 0.7

Version 0.8.0 changes what the main session gets by default.
The walls do not change: every guard denies and asks as before.

| | 0.7 | 0.8 |
| --- | --- | --- |
| Each prompt of the main session | the seven gates and up to three lessons | one `agent-steddy meter:` line of facts |
| After each turn that used tools | nothing | the meter line |
| A subagent at its start | nothing from the hooks | the seven gates (`guided.agents`) |
| Lessons | added to the prompt | pulled with `agent-steddy lessons find`, as the lessons skill says |
| Hand-back check | a status, a verification level and a retro | the ports you list, and only the items you list |
| Premise nudge | an instruction | a fact |

To keep the 0.7 behavior for a main session that runs a weaker model, set `"reminder": {"enabled": true}` and `"recall": {"prompt": true}`.
To keep the 0.7 hand-back items, copy the `handback.required` list from [the config reference](docs/config.md#hand-back-check).
To give fewer subagents the gates, set `guided.agents` to the agent types that need them.

## Install

In your project's folder:

```bash
claude plugin marketplace add DalatHappyFarm/agent-steddy --scope project
claude plugin install agent-steddy@agent-steddy --scope project
```

Then start a new Claude Code session there.
Hooks load only when a session starts.
So a session that was already open when you installed has none of them, even though the plugin shows as enabled.
Inside such a session the `agent-steddy` command prints a warning when its hooks are not running.

## Set it up with your agent

Paste this into that session:

```text
Set up the agent-steddy plugin in this repo. It is installed. Its files are in
the folder that `dirname "$(dirname "$(command -v agent-steddy)")"` prints.
Read README.md, templates/README.md and docs/config.md there first.
Change only .claude/, docs/agents/, CLAUDE.md and .gitignore, and ask me
before you touch anything else.

1. Write .claude/agent-steddy.json with only the keys this repo needs.
   Model it on examples/acme/.claude/agent-steddy.json. Set workingBranch,
   verifyCommand (the one command that proves a change here, such as tests
   plus lint), and our deploy and publish commands under
   commands.askFromSubagent or commands.deny.
2. Copy templates/roles/orchestrator.md into docs/agents/roles/ and
   templates/brief.md into docs/agents/. Write one role card in
   docs/agents/roles/ for each kind of work this repo has. Ask me before
   you add subagent files to .claude/agents/.
3. Add the line @docs/agents/walls.md to CLAUDE.md, so that every session
   reads the walls. If the file is missing, create it with a # Walls heading.
4. Run the verifyCommand once, and `agent-steddy metrics selftest`. If that
   says the hooks are not live in this session, tell me so now.
5. Commit these files by path on a new branch. Do not push. Tell me what
   you set and why.
6. Then tell me to start a new Claude Code session in this repo, and what to
   check there: `agent-steddy metrics selftest` must say the hooks are live,
   and only after that `git stash` must come back denied by the hook.
```

After that the hooks work on their own, and the agent records each task with the finish skill.
Once a week, run `agent-steddy lessons check` to see which rules repeat.

## Learn more

- [Reference](docs/reference.md): how a task flows, every hook, built-in rule and command.
- [Config](docs/config.md): every key of `.claude/agent-steddy.json` and every file format.
- [Gates skill](skills/gates/SKILL.md): the playbook for guided agents and briefs.
- [Lessons skill](skills/lessons/SKILL.md): when and how an agent pulls and records a lesson.
- [Ready skill](skills/ready/SKILL.md): give a project one check an agent runs alone, and judge what it is worth.
- [Finish skill](skills/finish/SKILL.md): gates 6 and 7, run as commands.
- [Example project](examples/acme/README.md): a config, agents and role cards, filled in.

## License

MIT, see [LICENSE](LICENSE).

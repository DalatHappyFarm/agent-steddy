# Reference

Everything the plugin does, in one page: how a task flows, the hooks, the built-in rules and the commands.
Start with the [README](../README.md) for what agent-steddy is and how to set it up; [config.md](config.md) has every key and file format.

## How a task flows

<!-- diagram source: docs/diagrams/flow.json -->
![agent-steddy: the main session gets facts and the walls, and a subagent gets the method.
A guided agent passes one task through seven gates, Intake, Recall, Shape, Act, Prove, Record and Deliver.
The meter adds one line of facts to every prompt and after every turn that used tools (context size, task time, Bash runs, last verify result, branch), and the prompt starts the task clock.
The Bash guard checks every command, in the main session and in a subagent, while timing and the secret scan watch it.
When the work is delegated, the agent guard checks a subagent before it starts, the start hook gives a guided subagent the seven gates, the write fence keeps a fenced agent inside its paths, and the stop check blocks a hand-back that leaves a dev port listening or misses a required item, once.
At gates 6 and 7 the finish skill records the decisions, a retro and a metrics line, the record files are committed by path, and record finish verifies the branch and merges it without pushing.](diagrams/flow.svg)

A guided agent passes every task through the same seven gates, from a one-line fix to a new feature; the [gates skill](../skills/gates/SKILL.md) says what each gate asks for.
The main session is not required to walk them: it gets facts, and the walls hold for it.
Hooks fire on events, not on gates:

- The session start hook (`session_start.py`) runs when a session starts, resumes or is compacted: when the branch has a resume note it points at it, then it adds a short description of the kit.
- The meter (`gate_reminder.py`) runs on every prompt: it adds the `agent-steddy meter:` line to the prompt and starts the task clock.
  `turn_meter.py` adds the same line after each model turn that used tools (`PostToolBatch`), for the main thread only.
  The seven gates and the recalled lessons join it only when a project turns on `reminder.enabled` or `recall.prompt`.
- When the work is delegated, `guard_agent.py` checks a subagent before it starts, `subagent_start.py` gives a guided subagent the seven gates as context when it starts, `guard_write.py` keeps a fenced agent inside its paths, and `stop_check.py` blocks a hand-back that leaves a dev port listening or lacks a required item, once.
- The Bash hooks run on every command, in the main session and in a subagent: `guard_bash.py` checks it, `tool_timing.py` times it (and states the fact when a command has failed twice in a row, with a pointer to "attack the premise") and `secret_output_scan.py` hides a secret in its output.
- Gates 6 and 7 are commands, not hooks: the [finish skill](../skills/finish/SKILL.md) records the decisions, the retro and the metrics line, commits the record files by path, and runs `agent-steddy record finish`, which verifies the branch, fast-forwards the working branch onto it and never pushes.
- Lessons are pulled, not pushed: the [lessons skill](../skills/lessons/SKILL.md) tells the agent to run `agent-steddy lessons find` before a change that is not trivial, after a failure and after a correction.

## Layout

```text
agent-steddy/
├── .claude-plugin/              plugin.json, and marketplace.json so this repo is its own marketplace
├── bin/agent-steddy             the command for metrics, records, lessons and resume notes (on the Bash PATH while the plugin is enabled)
├── hooks/hooks.json             which script runs on which Claude Code event
├── scripts/                     the hook scripts and the command's code (Python, standard library only)
├── skills/                      the method: the gates skill, the finish skill and the lessons skill
├── templates/                   agent, role card and brief templates for a project to copy
├── examples/acme/               an example project: config, agents and role cards
├── docs/                        config reference, roadmap and the diagrams
├── .github/workflows/test.yml   the tests and the lint on every push and pull request
└── tests/                       unit tests for the scripts, the hooks run on the example project, and a check that the docs agree with the code
```

## Built-in Bash rules

A hook on the Bash tool checks every command before it runs.
Each built-in rule has an id, and the id leads the reason the agent sees, for example `[git-stash] Never git stash ...`.
A deny stops the command; an ask makes the owner confirm it, in the main session and in a subagent.

| Rule id | Decision | What it stops |
| --- | --- | --- |
| `git-stash` | deny | `git stash`, `push`, `pop`, `apply`, `drop` and the other forms, which hide the changes other agents are working on. `git stash list` and `git stash show` only read and pass. |
| `git-reset-hard` | deny | `git reset --hard`, which discards uncommitted work. |
| `git-checkout-all` | deny | `git checkout .` and `git checkout -- .`, which overwrite every uncommitted change. |
| `git-restore-all` | deny | `git restore .` and `git restore --staged .`, which discard or unstage everything. |
| `git-clean-force` | deny | `git clean -f`, `-fd`, `-fdx` and `--force`, which delete untracked files. |
| `git-add-all` | deny | `git add .`, `git add :/`, and `-A`, `--all`, `-u` or `--update` with no pathspec, which stage files other agents are editing; an exclusion alone, such as `':!a'`, does not count as a pathspec. `git add -A docs` and `git add -u a.ts` stage only the paths named and pass. |
| `git-commit-all` | deny | `git commit -a`, `-am` and `--all`, which commit other agents' changes. |
| `git-branch-force-delete` | deny | `git branch -D`, and `-d` together with `-f`, which can lose commits. |
| `git-push-force` | ask | `git push` with `--force`, `-f`, `--force-with-lease` or a `+refspec`. |
| `grep-recursive` | deny | `grep -r`, `-R` and `--recursive` (also `egrep` and `fgrep`); use `rg` instead. |
| `sed-in-place` | deny | `sed -i` without a suffix argument, and `--in-place`; they behave differently on macOS and Linux. |
| `secret-read` | deny | Reading `.env`, `.env.*` (not `.env.example`), `*.env.local` or a glob such as `.env*` with `cat`, `grep`, `sed`, `head` and similar, and `source .env` followed by an echo of a variable. What prints no value passes: `rg` and `grep` with `-c`, `-q` or `-l` (and `-L` for grep), `cut -d= -f1`, and an echo of a status or argument such as `$?`, `$#`, `$1` or `${pipestatus[1]}`. |
| `env-dump` | deny | `printenv` and a bare `env`, which print every environment variable. A pipe straight into an `rg` or `grep` that prints only counts, file names or nothing (`-c`, `-q`, `-l`) passes, as in `env \| rg -c '^NAME='`. |
| `pipe-before-commit` | deny | A pipeline chained with `&&` to a later `git commit`, such as `go test \| tail -5 && git commit`, with no `set -o pipefail` before it: the `&&` reads the status of `tail`, not of the tests. |

Every rule looks through `NAME=value` prefixes, `env`, `sudo`, `command`, `nohup`, `time`, `nice` and `exec`, the package runners `npx`, `bunx` and `exec` and `dlx` of npm, pnpm and yarn, and reads the script of `bash -c`, `sh -c` and `zsh -c`.
The project config can add its own rules (`commands.deny`, `commands.alwaysAsk`, `commands.askFromSubagent`) and turn a built-in rule off by id (`guards.disable`).
A deny beats an ask, and a built-in rule beats a config rule.
See [docs/config.md](config.md) for the details and the limits of the matching.

## Agent rules

Four more hooks keep delegated agents inside their lane and give them a frame.
Agents shipped in a plugin ignore the `hooks` field of their frontmatter, so these rules live in plugin hooks that read `agent_type` from the hook input.
Each one reads its keys from the project config.
The agent guard, the write fence and the stop check do nothing until their keys are set, and the stop check is off until a project opts in; the start hook guides every subagent by default.

| Hook | Runs | What it blocks |
| --- | --- | --- |
| `guard_agent.py` | before the tool that starts a subagent (`Agent`, and `Task`, its older name) | An agent type that matches no pattern of `agents.allowed`, and a passed `model` that lacks the model name `agents.models` gives that type. |
| `subagent_start.py` | when a subagent starts (`SubagentStart`) | Nothing: it cannot block. It adds `reminder.text`, the seven gates by default, to the context of a subagent whose type matches `guided.agents` (`["*"]` by default), and never to the built-in read-only types `Explore`, `Plan`, `statusline-setup` and `claude-code-guide`. |
| `guard_write.py` | before `Write`, `Edit`, `MultiEdit` and `NotebookEdit` | A write outside the path prefixes of `agents.writeFences`, for an agent type that has a fence. A prefix is relative to the worktree that holds the file, so one entry covers every worktree of the repo. The main session and unfenced agents are not fenced. |
| `stop_check.py` | when a subagent is about to stop | A hand-back that lacks a `handback.required` item (none by default; [guided hand-back](config.md#guided-hand-back) lists a status, a verification level and a retro line), or a dev port of `resources.ports` that is still listening, for an agent type in `handback.agents`. It blocks once. |

The write fence guards the file-writing tools only; a write through the Bash tool is not fenced.
See [docs/config.md](config.md) for the keys and the matching rules.

## Measure and record

Five more hooks run around the work: two collect the data, and three give the main session facts: the resume pointer and the short description, and the meter line at each prompt and after each turn.
The `agent-steddy` command turns the data into numbers and keeps the record of decisions and lessons, and the resume notes for a task that stops early.
The data and the notes are local state in the git common dir (`.git/agent-steddy/`), shared by every worktree and never committed.

| Hook | Runs | What it does |
| --- | --- | --- |
| `tool_timing.py` | before and after every Bash command | Logs how long the command took, the session, the agent and whether it failed, with the command normalized (no `cd` prefix, relative paths, no heredoc body, secrets redacted). After a failure that is the second or later in a row for the same command in the session, it adds the premise nudge: one line that states how many times the command failed in a row and names the gates skill rule "attack the premise" (`nudges.premise` turns it off). Before each command it also writes the marker of the session, which lets the `agent-steddy` command warn when the hooks do not run in its session ([hooks live check](config.md#hooks-live-check)). |
| `secret_output_scan.py` | after every Bash command | Replaces a secret in the output the agent reads with `[REDACTED:<pattern>]` and tells the agent to report it. After a failed command it can only warn. It never prints the value. |
| `session_start.py` | when a session starts, resumes, is cleared, is compacted or is forked (`SessionStart`) | Adds to the context, first, the line `Resume note for <branch> from <date>: run agent-steddy resume before you start.` when the checked out branch has a resume note, then a short description of the kit: the meter line and the verify command that `record finish` runs ([session description](config.md#session-description); `meter.enabled` turns it off). |
| `gate_reminder.py` | when a prompt is submitted | Adds the meter line to the prompt context: the context size, the task time, the Bash runs and failures of the session, the last verify result, the branch and the uncommitted files ([meter](config.md#meter); `meter.enabled`). With `reminder.enabled` it adds the seven gates (or `reminder.text`) first, and with `recall.prompt` up to three recorded rules that match the prompt last. One more line comes while a rule is seen twice and not promoted, or broke after its promotion. It starts the task clock when no task is pending (not on a background task's notification). |
| `turn_meter.py` | after each model turn whose tool calls finished (`PostToolBatch`) | Adds the same meter line to the context, for the main thread only: it prints nothing for a subagent, and with `meter.enabled` off. The context part shows the window when the input gives it, as `context 48k / 1000k tokens`. It does not start or touch the task clock and adds no learning loop line. |

| Command | What it does |
| --- | --- |
| `agent-steddy metrics start "<task>"` | Names the task and starts its clock; a running named task is kept. |
| `agent-steddy metrics log --task T --size M --type new --verify-first-pass yes` | Appends one line (minutes, minutes since the prompt, defects found, first-pass verification) to `records.metrics`. While the task still has its auto name, `--task` is required: the command refuses (exit 2), writes nothing and keeps the clock. So does a clock that ran more than 480 minutes, a working day: `--minutes <active minutes>` is then required. |
| `agent-steddy metrics report` | Weekly tables of tasks (medians of the minutes, with the rows over 480 minutes listed below as a clock left open) and of git rework, then a verdict on the last two weeks that have tasks: minutes by size and the first-pass share are faster or slower, better or worse, no measurable difference, or inconclusive, with the number of tasks of each week. |
| `agent-steddy metrics slow` | The Bash commands that take the most time, grouped. |
| `agent-steddy record decision "<area>" "<text>"` | Appends a line to `records.decisions`. |
| `agent-steddy record lesson --task T --roles a,b --worked W --exposed E --rule R --key K --when W [--from owner] [--new]` | Puts a dated entry at the top of `records.lessons`; `--rule`, `--key` and `--when` repeat, one of each per rule. A rule other than `none` needs a key, a slug such as `commit-by-path`, and a When, the situation it applies to; without a key nothing is written and the closest recorded rules are listed. A key recorded a second time prints a notice with the promote command, a promoted key recorded again prints that it broke after its promotion, and a new key that looks like a recorded rule, or whose closest rule is promoted, is refused unless `--new`; the three closest rules are listed. |
| `agent-steddy record finish <branch>` | Runs `verifyCommand` on the branch, fast-forwards `workingBranch` onto it, deletes it and its resume note; it refuses when the verify fails and never pushes. |
| `agent-steddy pause --intent I --done D --next N [--open O] [--pitfalls P] [--files a,b]` | Writes the resume note of the current branch: the date, the HEAD commit, the diff against the base, the uncommitted files, then the intent, what is done and verified, the open decisions, the next step, the key files and the pitfalls. It commits nothing. |
| `agent-steddy resume [--branch B] [--clear]` | Prints the branch's resume note, the commits and uncommitted files since it, and a reminder that the note is a claim, not evidence; `--clear` deletes the note. |
| `agent-steddy guard "<command line>" [--agent T] [--expect deny\|ask\|allow]` | Prints the Bash guard's verdict on a line, from the built-in rules and the project's; with `--expect` it exits 1 unless the verdict is that one, so an eval case can show that a deny rule stops the recorded failure. |
| `agent-steddy guard --cases [<file>]` | Runs the recorded cases of the file, by default `records.guardCases`, one `<deny\|ask\|allow> [@<agent-type>] <command line>` a line, and prints a line for each verdict that differs and a summary; exit 1 when one differs, 2 for a missing file or a malformed line. A verify command runs it, so a config edit or a plugin update that changes a verdict fails. |
| `agent-steddy lessons check [--quiet]` | Lists the rules seen twice and not promoted, the promoted rules recorded again with no eval case, the rules with no When, the Rule lines with no key (with a suggested key) and the role cards to prune; `--quiet` prints the one reminder line, or nothing. |
| `agent-steddy lessons find "<query>" [--top N]` | Prints the rules that fit a task, best first: BM25 over each key's words, rule texts and When lines, retired rules left out. |
| `agent-steddy lessons promote <key> --to <role\|walls> [--text T] [--force]` | Writes a repeated rule as the last bullet of the role card's Pitfalls, or into `records.walls`, and marks its Rule lines ` [promoted -> <path>]`. |
| `agent-steddy lessons promote <key> --to guard --pattern P [--text T] [--force]` | Turns a repeated rule into a guard: adds the pattern `P` to `commands.deny` of the project config, adds `deny P` to the guard cases file, and marks its Rule lines ` [promoted -> guard: P]`. It refuses a pattern that the guard does not deny. |
| `agent-steddy lessons retire <key> [--by K]` | Marks a rule that no longer holds ` [retired]`, or ` [retired -> K]`; find, check and record then leave it out. |
| `agent-steddy lessons eval [--key K] [--judge] [--model M] [--bare]` | Runs the eval cases in `records.evals`: each Check command, and with `--judge` the cases that `claude -p` answers and judges against their criteria (`--bare` answers without the walls and the lessons, to see whether a case needs them); a summary by kind (seen, new), exit 1 when one fails. |

Claude Code puts the plugin's `bin/` folder on the Bash tool's `PATH` while the plugin is enabled; Claude.ai and Cowork do not install a plugin that has one.
Hooks load only when a session starts, so inside a session the command warns on stderr when this plugin's hooks did not run there (the plugin was installed, enabled or updated after the session started), or run another copy than the one that was called; `agent-steddy metrics selftest` states the result in one line.
See [docs/config.md](config.md) for the clocks, the file formats, `finish`, the resume notes, the learning loop and the keys.

## Method

The method has four parts.

- The [gates skill](../skills/gates/SKILL.md) is the playbook of a guided agent and of a brief: the walls, the seven gates, the rules inside the gates, task sizing, the verification ladder, roles and the learning loop; its description tells Claude when to load it, and the main session need not walk it.
- The [lessons skill](../skills/lessons/SKILL.md) tells an agent when to look up a recorded rule and when to record one, so lessons are pulled and not pushed.
- The [finish skill](../skills/finish/SKILL.md) runs gates 6 and 7 as commands: the decisions, the retro, the metrics line, the commit of the records, the merge and the report.
- The [templates](../templates/README.md) hold an orchestrator role card, the shape of a role card, an agent file for each kind of agent and the brief for a subagent; a project copies them and fills in the placeholders.

The gates skill marks which walls a hook enforces and which ones a person has to keep.

### Ideas from

Several ideas in the method come from [pstack](https://github.com/cursor/plugins/tree/main/pstack), a skill pack for coding agents by Lauren Tan (MIT license): pausing a task with a resume note and picking it up from the note and git, a green test that proves only what it measures, a check that counts as enforced only after it failed on the recorded error, two questions before a rule is written, a budget in the brief, auditor findings that carry the command that shows them, a status at the top of a hand-back, a verdict that comes with a metric, and seven principles that became the rules inside the gates (delete before you build, one place for each decision, build the lever, verifiable units, fix where the system first went wrong, attack the premise, do not wait for what can be undone).
The kit's code and wording are its own, and pstack's own skills are a separate install (see [Works with pstack](#works-with-pstack)).
The feedback memory of version 0.5.0 (a When line per rule, `lessons find` with BM25, and lesson evals with seen and new cases) follows a post by Việt Trần on keeping the knowledge a skill gathers as structured, searchable and testable items.

The walls-not-gates design of version 0.8.0 (a meter of facts for the main session, a short description of the kit instead of rules, and a frame only for the agents that need one) follows [Freehand](https://github.com/microsoft/FreeHand) by Microsoft Research (MIT license).
Its paper reports that preset workflows help weaker models and hold frontier models back.
The kit does not use Freehand's code.

## Works with pstack

The kit covers process and guardrails: the gates, the walls, the hooks, the records and the learning loop.
It says little about engineering judgment, such as modeling the domain, boundaries, types, idempotent operations, migrating callers and testing behavior.
[pstack](https://github.com/cursor/plugins/tree/main/pstack) covers that with one principle skill for each principle (`principle-model-the-domain`, `principle-boundary-discipline`, `principle-type-system-discipline`, `principle-make-operations-idempotent`, `principle-test-behavior-not-implementation` and more), so the two fit together.
Install it next to the kit with:

```bash
npx skills add backnotprop/pstack
```

When a project has principle skills installed, the gates skill has the agent load the ones that fit the roles in play at gate 2, and each role card names its own on a `Principles:` line.
The kit does not depend on pstack and works without it.

## Example project

[examples/acme](../examples/acme/README.md) is a small complete project for a made-up company: the config, the four agents filled in from the templates and their role cards.
`tests/test_example_project.py` runs the real hook scripts and the command against it, so the config, the agents and the hooks are proved together.
Copy it as a starting point, and read it next to the [config reference](config.md).

## Develop

```bash
claude plugin validate .
python3 -I -m unittest discover -s tests
claude --plugin-dir /path/to/agent-steddy    # a session with the plugin loaded
```

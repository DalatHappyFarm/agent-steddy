---
name: gates
description: The playbook for a guided agent and for a brief. It covers the walls, the seven gates (intake, recall, shape, act, prove, record, deliver) and the rules inside the gates. It also covers task sizing, the verification ladder, roles and the learning loop. Load it before you plan, split or brief agent work, and before you record a finished task. A strong main session may read it as reference, and it does not need to walk the gates.
---

# Gates

This page is the playbook for guided agents and for briefs.
The `SubagentStart` hook gives a guided subagent the seven gates, and a brief tells the agent to follow them.
A guided agent passes every task through the same seven gates inside the same walls, from a one-line fix to a new feature.
A guided agent skips no gate.
The main session is not required to walk the gates, because a strong model chooses its own steps.
The walls below hold for the main session as well.

The gates do not change.
What happens inside a gate depends on the role of the agent.
A small task passes a gate in one thought.
A large task leaves a written artifact at each gate.

The kit's hooks enforce what a machine can check.
This page holds the rest, and each wall says which hook or rule enforces it, or that no hook or rule does.

## Walls

The walls hold in every role, for the main session and for every subagent.
The table lists the walls of the kit.
A project adds its own walls in the walls file (`records.walls`, `docs/agents/walls.md` by default).
When a rule repeats, `agent-steddy lessons promote <key> --to walls` appends the rule to that file.

| # | Wall | Enforced by |
| --- | --- | --- |
| 1 | Secrets stay in their files: no reading a secret file into the conversation and no dumping the environment. | Built-in `secret-read` and `env-dump` deny the commands; the secret output scan redacts known patterns in the output of a command that succeeded, and only warns after a failed one. |
| 2 | Only the owner's explicit ask publishes, deploys or pushes, and subagents never deploy or publish. | Project config lists the commands in `commands.deny`, `commands.askFromSubagent` and `commands.alwaysAsk`; built-in `git-push-force` asks for a force push. |
| 3 | No destructive git on a tree that agents share: no stash, no hard reset, no whole-tree checkout or restore, no forced clean. | Built-in `git-stash`, `git-reset-hard`, `git-checkout-all`, `git-restore-all` and `git-clean-force`. |
| 4 | Stage and commit by path, never everything at once. | Built-in `git-add-all` and `git-commit-all` deny the forms that take everything; committing by path is a practice the kit does not check. |
| 5 | A branch with unmerged commits is never deleted by force. | Built-in `git-branch-force-delete`. |
| 6 | The owner's own browser, tabs and accounts are never used; throwaway profiles are used instead. | Not enforced; the agent prompts state it. |
| 7 | Numbers come from code or a script, never from memory. | Not enforced. |
| 8 | Only what was verified is reported as verified; inferences are labeled, and failures are reported as failures. | Partly: built-in `pipe-before-commit` denies a commit chained with `&&` after a pipeline, whose status is its last command's; the rest is not enforced. |
| 9 | Owner decisions that are hard to reverse are asked, or logged as assumptions, never made silently. | Not enforced; `agent-steddy record decision` writes them down. |
| 10 | A subagent starts only with an agent type the project allows, and a model it is started with must match the one the project sets for that type. | `guard_agent` with `agents.allowed` and `agents.models`. |
| 11 | A fenced subagent writes only inside its write fence. | `guard_write` with `agents.writeFences`; a write through the Bash tool is not fenced. |
| 12 | A subagent's hand-back carries the items the project requires. | `stop_check` with `handback.agents` and `handback.required`; with `resources.ports` it also blocks a dev port left listening. It blocks once. |

A rule matches the usual forms of a command, not every way around it.
The config reference states [the limits](../../docs/config.md#command-matching).

## Gates

| Gate | Purpose | Output | Do not pass if |
| --- | --- | --- | --- |
| 1 Intake | Understand the real goal, the scope, the size (S, M or L) and the type (bug, feature, review, analysis, content). | One sentence that restates the goal and the scope; M and L tasks name the task with `agent-steddy metrics start "<task>"`. | An ambiguity that changes the result is neither asked nor logged as an assumption. |
| 2 Recall | Load the walls (the table above and the project's walls file, `records.walls`), the role card of each role in play, and the lessons that fit: `agent-steddy lessons find "<the goal and the plan in a sentence>"`, plus the ones the prompt hook added. When the project has principle skills installed (for example pstack's `principle-*`), load the ones that fit the roles in play, such as the ones the role card names on its `Principles:` line. | A short list of the traps to avoid this time. | Work starts before the walls file and the role cards were read. |
| 3 Shape | Pick the roles and the split, check the side effects on existing behavior, and define Done. | The roles, the split and Done written down; a large task has a spec before any work starts. | Nobody can say what done means, or an owner decision is still open. |
| 4 Act | Do the work to the role's standards. | The smallest correct change, in the right place and in the files assigned. | A wall or a role rule is broken. |
| 5 Prove | Act as the adversary: evidence, not promises; reproduce a bug before fixing it. | Evidence at the level chosen on the ladder below: test output, screenshots you looked at, numbers from code, and subagent reports checked with your own eyes. | Anything is red, a screenshot was not looked at, a claim has no evidence, or a green test is read as proof of more than it measures. |
| 6 Record | Log the decisions, write the retro, and add the metrics line. | `agent-steddy record decision` lines, one `agent-steddy record lesson` entry (a rule other than `none` takes `--key`), and one `agent-steddy metrics log` line. | A mistake reached the owner without a lesson entry. |
| 7 Deliver | Report to the owner, merge the verified branch with `agent-steddy record finish <branch>`, and release what the task started. | The report: what changed, the evidence, what was not done and why, and what the owner must do. | Done from gate 3 is not met. |

Gate 7 never deploys, publishes or pushes unless the owner asked for that exact action.
The [finish skill](../finish/SKILL.md) has the commands of gates 6 and 7.

## Rules inside the gates

This section tells how to work inside a gate.
It groups each rule by the gate that the rule applies to.
Each rule comes from one of the principle skills of pstack (see [Ideas from](../../docs/reference.md#ideas-from)).
The `(pstack: <name>)` at the end of a rule names that principle.
The rules are judgment, and no hook enforces them.
One mechanism points at a rule: the premise nudge, under Prove.

### Act

- **Delete before you build.**
  Delete dead code, stale references and speculative guards first.
  Add no validator or guard that the spec does not ask for. (pstack: subtract-before-you-add)
- **One place for each decision.**
  Keep each decision in one place and point to it instead of copying it. (pstack: laziness-protocol)
- **Build the lever.**
  For non-trivial repeated work, do the first unit by hand.
  Build the smallest script that does the work.
  Prove the script: run it again on that unit and compare the two results.
  Never fan out subagents to do by hand what a script can do.
  Commit the script when the work outlives the session. (pstack: build-the-lever)

### Act and Prove

- **Verifiable units.**
  End each unit of work in a state that you can check.
  Check each unit before the next one starts.
  Order the commits as an argument, with the failing test first and the fix on top.
  Make each commit stand on its own. (pstack: sequence-verifiable-units)

### Prove

- **Fix where the system first went wrong.**
  Ask why until the answer is a wrong decision in the code, not the effect of an earlier fault.
  A guard is a fix only when the state it handles is valid.
  When that state should never exist, find what creates it.
  Read the real error and the real state instead of guessing.
  Fix every place that has the same pattern. (pstack: fix-root-causes)
- **Attack the premise.**
  When two fixes that rest on one premise fail the same check, stop.
  Write the premise as one sentence.
  Make an observation that would differ if the premise were false.
  Follow the evidence.
  Make no third fix before that.

  The premise nudge points at this rule.
  When the same Bash command fails twice in a row in the session, the `PostToolUseFailure` hook `tool_timing.py` adds a line.
  The line states the count and names this rule.
  `nudges.premise` turns it off. (pstack: attack-the-premise)

### Deliver

- **Do not wait for what can be undone.**
  Do reversible work (code, notes, splitting work) first, and present it after.
  Only the irreversible actions wait for the owner, and walls 2 and 9 name them. (pstack: never-block-on-the-human)

## Pause and pick up

An M or L task that stops before gate 7 leaves a resume note.
The next session then carries on from what is on disk and does not redo the work.
The note is a short file for one branch.
The [config reference](../../docs/config.md#resume-notes) gives the shape of the note and says where it lives.

Pause when the session is about to end or when the owner says stop.
Pause also when Claude Code is about to summarize the context.
A small task that finishes in one go needs no note.

```text
agent-steddy pause --intent "<what the task is for>" --done "<what is done, and how it was verified, with the ladder level>" --next "<the first thing to do>" [--open "<decisions still open>"] [--pitfalls "<what to watch for>"] [--files a,b]
```

- Finish the atomic step you are in, or back out of it, and start nothing new.
- Commit your own finished units on your task branch by path, as at any other time.
- Never pause by opening a pull request or by pushing: those are the owner's call (wall 2).
  Never pause by committing work in progress to a shared branch either.
  A half-done commit there hands every other agent a broken tree.
- `pause` writes the note and commits nothing.
  When the project wants other machines to see a note kept in the repo, commit it by path.

Pick up a paused task:

1. Run `agent-steddy resume`.
   The `SessionStart` hook adds the line `Resume note for <branch> from <date>: run agent-steddy resume before you start.` when the checked out branch has a note.
   After Claude Code summarizes the context, that line points to the note.
2. Read what changed since the note.
   `resume` lists the commits after the note's HEAD and the uncommitted files.
   `git log` and `git diff` against the base (`workingBranch`) show the rest.
3. Check again what the note says is done.
   Use a check that covers only that claim: the verify command, or the ladder level that the note names.
   A previous session's self-assessment is not evidence (wall 8), the same as a subagent's report.
4. Do not redo what git shows is done.
   Carry on from the note's Next step, and settle the open decisions the note lists.
5. At gate 7, `agent-steddy record finish` deletes the note.
   When the task ends without a merge, `agent-steddy resume --clear` deletes it.

## Sizing a task

- S: one file or a small tweak, under about ten minutes.
  Gates 1 to 3 take one thought.
  Gate 5 is one check at the lowest level that fits.
  Gate 6 is the retro line.
- M: a feature slice across several files.
  Write Done down.
  Collect evidence at the ladder level.
  Then record the retro and the metrics line.
- L: cross-cutting work, new pages, a data model or a brand change.
  Write a spec at gate 3.
  Get the owner's answer on each open decision.
  Run parallel subagents only as the orchestrator role allows.

## Verification ladder

A green test proves only what the test measures.
Before you call a result proof, say what the test would have caught if the change were wrong.
Also say what the test cannot see.
A test of a helper does not prove the page that calls the helper.
A test that fakes a call does not prove the call.

When the claim is wider than the measurement, use a check that measures the claim.
If you do not use such a check, report the claim as unproven.

Pick the lowest level at which this change could still be caught if it were wrong.
When the diff alone decides the result and tests pin it, you need no runtime check.
A value swap, a rename, and a copy or docs edit are examples.
When the owner says they will review visually, take no screenshots.

| Level | Change type | Evidence |
| --- | --- | --- |
| L0 Static | Value swaps, copy, docs, renames, and config that holds no native settings. | `rg` shows the old value is gone, and the project's `verifyCommand` passes. |
| L1 Unit | Logic in services, domain code, hooks or sync. | Targeted tests first, then the project's `verifyCommand`. |
| L2 Headless web | Layout or CSS of a web page. | Headless screenshots of the changed pages at one phone and one desktop width; a tablet width only when a breakpoint changed. |
| L3 Running app | Interaction, navigation or gestures that tests cannot show. | The running dev server or app, reused; screenshots of the changed screens only. |
| L4 Native | Native modules, native configuration, dependencies with native code, SDK upgrades. | One build and a launch smoke test; a config-only check runs in a throwaway copy of the project. |
| L5 End-to-end | Bug fixes (reproduce end to end first), onboarding, navigation or data flow changes, release checks. | Only the end-to-end flows that touch the changed area; the full suite before a release or a risky merge. |

When you need a runtime check:

- Reuse what is already running.
- Never rebuild native code for a change that is only JavaScript.
- Jump straight to the screen with a deep link or a test hook instead of walking through onboarding.
- Capture the changed screens.
  Capture one neighbor only when a shared component changed.
  Use the smallest supported size, unless the problem depends on size.
- Look at every screenshot you take.
- Limit the setup to ten minutes.
  When the setup fails for infrastructure reasons, stop and report.
  Do not fight the failure.

### Release what the task started

Before the report, stop what the task started and no longer needs.
These are dev servers, simulators, headless browsers, watchers and background polls.
Find what still listens with `lsof -nP -iTCP -sTCP:LISTEN`.
Delete throwaway copies and temp folders, unless the report needs them as evidence.
Keep what the owner asked to keep.
Say so in the report.

## Roles

A role is a set of standards for one kind of work.
Each role has a card in the project's roles folder.
Every card has the same shape: mission, reads, standards (with the engineering principles the role applies), done, pitfalls, tools and handoff.
The agent reads the card of each role it plays at gate 2.
The [templates](../../templates/README.md) hold the empty shape and a filled orchestrator card.

By default, the main session is the loop.
It plays a role by reading the card of that role, and it does the work itself.
A role becomes a subagent only when it earns it:

1. It reads far more than it hands back, so its reads would bloat the main context.
2. Its work must be independent of the author, as for a verifier or an auditor.
3. It runs in parallel with other units.

Folding a subagent into the main session has a cost to weigh.
A subagent that runs on a cheaper model does its reads there.
When you fold the subagent, those reads move onto the model of the main session.
This can cost more tokens than it saves.
Measure the tokens and the minutes of a few real tasks both ways before folding.

| Role | Typical work |
| --- | --- |
| Orchestrator | Splits the work, briefs the subagents, checks what comes back, and merges. |
| Implementer | Changes the code or the content of one area. |
| Verifier | Runs runtime checks at ladder levels L2 to L5, and edits tests only. |
| Auditor | Reads and researches, and writes only its own report. |
| Docs writer | Writes documentation and copy that need no code change. |

The orchestrator splits before it acts.
It picks one mode for each unit of work:

- Do it yourself for small work: a few files, a tweak, or a tight look-fix-look loop.
- Use one subagent for large work that runs in sequence, or for units that share files.
- Use parallel subagents only for two or more sizable units.
  Each unit takes about fifteen minutes or more.
  The units touch disjoint files and need nothing from each other until the end.

Each subagent gets a brief that states its verification level (`Verify at`) and why.
Pass `isolation: "worktree"` to the Agent tool when a subagent's scope could overlap another's.
Integrate every branch of a round first, then verify once.
Checking each branch and then again after every merge repeats the same checks.

## Learning loop

The kit counts the repeats and writes the promotion; a person or an agent keeps the judgment.

1. Write a retro at gate 6 for every task.
   Write Worked, Exposed and a Rule line for each rule worth keeping.
   Ask whether any step was slow or repeated.

   Before you write a Rule line, test the rule with two questions.
   The questions are: will it still be true in six months, and would it make a later agent decide differently?
   If the answer to either is no, write `none`.
   Something that happened once is a fact for the Exposed line, not yet a rule.
   Several problems that each pass the two questions are several rules.
   Use one `--rule`, `--key` and `--when` for each rule, so the kit counts each rule on its own.

   Record the rule with `agent-steddy record lesson ... --rule R --key K --when W`.
   Add `--from owner` when the owner had to point it out.
   A rule other than `none` takes a key, a lowercase slug such as `commit-by-path`.
   The same rule recorded again takes the same key.
   Without a key, the command writes nothing, exits 2 and lists the closest recorded rules.
   So you choose the key by comparison, not from memory.

   The command also refuses a new key the same way when the key looks like a recorded rule, by its words and its When.
   It lists the three closest rules.
   When the rule is the same as a listed rule, re-run with `--key <existing>`, so the kit counts the repeat.
   When the rule is a different one, re-run with `--new`.

   The When is the situation that the rule applies to.
   Write the When in the words an agent would use at that moment.
   An example is "about to report that a test run passed from a command whose output went through a pipe".
   `lessons find` and the prompt hook match on the When.
   A label such as "exit codes" finds nothing.
2. A rule seen a second time moves into the Pitfalls of the matching role card.
   After the write, the command prints `<key> is now seen <n> times`.
   It also prints the `agent-steddy lessons promote <key> --to <role>` command, with the roles of those entries, most common first.

   `agent-steddy lessons check` lists every rule that is due.
   While any rule is due, the prompt hook adds one line below the meter (or the guided reminder).
   So you do not have to remember a repeat.
3. A role rule broken a second time, or any rule about safety, data or money, moves into the walls file instead: `agent-steddy lessons promote <key> --to walls`.
   You record a promoted rule that breaks again under its own key, not under a new one.
   The command refuses a new key when its closest recorded rule has a promotion, until you choose.
   The old key prints that the rule broke after its promotion.

   When a machine can check the rule, the rule also becomes a check.
   A check is a project config entry such as `commands.deny`, `agents.writeFences` or `handback.required`, a hook, a test, or a new built-in rule in the kit.
   A check counts as enforced only after it failed on the error the lessons recorded.
   Run the check on that case.
   Keep the output in the report.
   For a deny rule, `agent-steddy guard "<the recorded command>" --expect deny` is that run.

   Keep the line in the guard cases file (`records.guardCases`, a line `deny <the recorded command>`).
   With that line, `agent-steddy guard --cases` in the verify command fails when a config edit or a plugin update stops denying the command.
   Until then, the rule stays prose in the Enforced by sense: written down, and not enforced.
   The walls table does not name the check.

   Keep that run as a lesson eval case (`records.evals`, `- Key: <key>`, `- Kind: seen`, a `- Check:` command).
   Add a `new` case that the agent has not met, so a pass shows that the rule generalized.
   A rule that broke after its promotion stays on the `lessons check` list until it has a case.
   It also stays on the learning loop line of the prompt hook.

   A rule that a script cannot check (judgment, wording, design) gets a case with a `## Prompt` and `## Criteria` instead.
   `agent-steddy lessons eval --judge` answers and judges that case with `claude -p`.
4. At each merge, prune.
   `agent-steddy lessons check` also lists role cards with more than 12 pitfalls, and pitfalls in one card that look alike.
   It also lists rules with no When line, and Rule lines with no key, each with a suggested key.

   Merge duplicate rules.
   Drop stale rules.
   Keep the cards short.

   Retire a rule that no longer holds: `agent-steddy lessons retire <key> [--by <key>]`.
   Do not delete it.
   Then `lessons find` stops returning the rule, and the history stays.
5. A procedure done by hand three times becomes a script, a make target or a skill.
6. Each week, run `agent-steddy metrics report`, `agent-steddy metrics slow` and `agent-steddy lessons check`.
   A command near the top by total time gets faster, or gets a written reason to stay.
7. After a plugin update, a model change or a rewrite of the role cards, run `agent-steddy lessons eval`.
   Add `--judge` when cases need a model.
   Do this before the next real task.

| Step | The command does | You decide |
| --- | --- | --- |
| Record the rule | `record lesson --key` refuses a rule with no key or no When, lists the closest recorded rules, and refuses a new key that looks like a recorded rule, or whose closest rule is promoted, unless `--new`. | Whether the rule is the same as one listed, the key of a new one, and the When. |
| Recall | `lessons find` ranks the rules by key, text and When; the prompt hook adds up to three. | The query: the goal, the plan or the step, in plain words. |
| Notice the repeat | `record lesson` prints the repeat notice; the reminder line and `lessons check` list the rules due. | Nothing to decide; read the notice. |
| Promote | `lessons promote` writes the bullet, with the dates, and marks every Rule line of the key as promoted. | The target: a role card, the walls file, or a check as well; and the final wording (`--text`). |
| Prune | `lessons check` lists the cards that are too long, the pitfalls that look alike, the rules with no When and the unkeyed rules; `lessons retire` marks a rule that no longer holds. | Which to merge, retire or drop, and how to word what stays. |
| Prove it stuck | `lessons check` lists a promoted rule recorded again until it has an eval case; `lessons eval` runs the cases. | The check, the case and its criteria. |

A promoted rule line ends with ` [promoted -> <path>]`, and a promoted key is no longer due.
A rule that breaks after its promotion needs a check that a machine runs, not another note.
Do not trust that check until it failed once on the broken case.

## Measuring

`agent-steddy metrics` measures the work.
The [config reference](../../docs/config.md#metrics) lists the clocks and the file format.

- `metrics start "<task>"` names the task and starts its clock.
  The command keeps a running named task.
  `--force` replaces it.
- `metrics log --size S|M|L --type new|feedback --verify-first-pass yes|no` appends one line and closes the clock.
  `log` also takes `--task`, `--roles`, `--agents`, `--exposed` and `--minutes`.
  - `--task` names the row for what was done.
    The command requires `--task` while the task still has its auto name.
    Without it, the command refuses with exit 2, writes nothing and keeps the clock.
  - `--minutes` is the active working time.
    A clock that ran more than 480 minutes stayed open over a break, so the command refuses it the same way.
    The command refuses until `--minutes <active minutes>` gives your honest estimate.
- `metrics report` prints three parts.
  - The first part is a weekly table of tasks.
    The table shows the count, new and feedback, median minutes by size, and median prompt minutes.
    It also shows the defects the owner found per task and the share of first-pass verifications.
    Below the table, the report lists the rows over 480 minutes as a clock left open.
  - The second part is a weekly table of commits by prefix, with the share of fixes.
  - The third part is a verdict on the last two weeks that have tasks.
    Read the verdict before you say that a number moved.
    With fewer than 5 tasks of a size in a week, the verdict says inconclusive.
    A gap smaller than half the spread of the weeks is no measurable difference.
- `metrics slow` prints the Bash commands with the most total time, grouped.

Two clocks run.
`minutes` covers the work from `start` to `log`.
`prompt_minutes` runs from the prompt that began the work, so it includes the discussion before `start`.
The clock stays local, and you never commit it.
You commit the metrics file.

The report should move toward fewer feedback rounds and fewer exposed defects per task.
It should also move toward more first-pass verifications, shorter minutes per size and a lower share of fix commits.

## Where things live

| What | Where |
| --- | --- |
| The walls and the gates | This skill; each agent prompt repeats the walls it needs, because a subagent does not see this conversation. |
| Role cards and their pitfalls | The project's roles folder, `records.roles` (`docs/agents/roles/` by default). |
| Lessons | `records.lessons`, newest first; each Rule line carries a key and a When line. |
| Lesson evals | `records.evals`, one Markdown file per case (`docs/agents/evals/` by default). |
| Resume notes | One file per branch in `.git/agent-steddy/resume/`, or in `resume.folder` when the project sets one. |
| The project's walls file | `records.walls`, `docs/agents/walls.md` by default; read at gate 2 with the walls above. |
| Decisions and assumptions | `records.decisions`. |
| Metrics lines | `records.metrics`. |
| Project settings | `.claude/agent-steddy.json`, see the [config reference](../../docs/config.md). |

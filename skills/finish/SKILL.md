---
name: finish
description: Gates 6 and 7 for a finished task. The steps are self-review, decisions, the retro, the metrics line, and a commit of the record files by path. They also cover the merge with agent-steddy record finish, the release of what the task started, and the report. Use when a task passed gate 5 and is ready to record and deliver.
---

# Finish

Run these steps from the project root.
Start only after gate 5 passes and you committed the work by path.
The [gates skill](../gates/SKILL.md) has the walls and the gates.

Use the commands for every record.
Never write the record files by hand.
The commands keep the formats that `agent-steddy metrics` and `agent-steddy record` read.
If a command refuses, read the reason.
Then fix the input.
Do not work around the command.

## 1. Self-review

Run `agent-steddy metrics slow --days 1 --top 5` to list the slowest Bash commands of the last day.
Name any slow or repeated step in the retro, in its Exposed or Rule line.

## 2. Decisions

Record each product decision, assumption and deviation from the plan, one command per decision:

```text
agent-steddy record decision "<area>" "<what was decided, and why>"
```

The area is a short tag of letters, digits, spaces and `_ . / -`, such as `core` or `docs`.
The text is one line.

## 3. Retro

Write the retro for every task, even a small one:

```text
agent-steddy record lesson --task "<task>" --roles <a>,<b> --worked "<one line>" --exposed "<one line, or none>" --rule "<one line, or none>" --key <slug> --when "<the situation it applies to>" [--from owner|review]
```

`--roles` is comma separated, and every value is one line.
`--rule`, `--key` and `--when` repeat when the task exposed more than one rule worth keeping.
Write one of each for every rule, in the same order.
Name the roles with the names of the role cards, such as `web` for `docs/agents/roles/web.md`.
Then the command can suggest the card to promote a repeated rule into.
The entry goes to the top of the lessons file, above the older ones.

Before you write the rule, test it with two questions.
The questions are: will it still be true in six months, and would it make a later agent decide differently?
If the answer to either is no, write `none`.
Something that happened once is a fact for the Exposed line, not yet a rule.

`--key` names the rule, a lowercase slug such as `commit-by-path`.
The same rule recorded again takes the same key.
A rule of `none` takes no key and no When.

For any other rule, the command refuses without a key.
It writes nothing, exits 2 and lists the closest recorded rules.
Read the rules.
When the rule is the same as a listed rule, re-run with `--key <existing>`.
When it is not, re-run with a new slug.

The command also refuses a new slug when the slug looks like a recorded rule, by its words and its `--when`.
It writes nothing, exits 2 and lists the three closest rules.
For each rule, the list shows its key, how often the kit counted it, whether it has a promotion, and its text.
When the rule is the same, use `--key <existing>`, so the kit counts the repeat.
When the rule is a different rule, use `--new`.

When the closest recorded rule has a promotion, the refusal says so.
The refusal also comes at a lower score than for another rule.
If this is the same failure, the promoted rule broke again, so record it under that key.
Pass `--new` only when it is a different rule.

`--when` is the situation that the rule applies to.
Write it the way an agent would put it at that moment.
An example is "about to report that a test run passed from a command whose output went through a pipe".
`agent-steddy lessons find` and the prompt hook match on it.
So name the step, the command or the file, not a category.
`--from owner` marks a rule the owner had to point out, and `--from review` one a review found.

When the command prints `<key> is seen again after its promotion to <path>`, the promoted rule broke again.
Another note will not hold it.
Add a check that a machine runs.
Show that the check fails on this case.

Keep that run as an eval case in `records.evals` (`- Key: <key>`, `- Kind: seen`, `- Check: <command>`).
Add a second case of kind `new`.
The learning loop in the gates skill has the details.

When the command prints `<key> is now seen <n> times`, the rule repeated and is due for promotion:

- Decide the target: the role card the rule belongs to, or the walls file.
  Use the walls file when the rule is about safety, data or money, or when a role keeps breaking it.
- When a machine can check the rule, also add a check.
  Examples are a `commands.deny` entry, a `handback.required` item, a hook or a test.
  The check counts as enforced only after you ran it on the error the lessons recorded and it failed there.
  Keep that output for the report.
  Until then, call the rule prose.
- Run the command that the notice printed, for example `agent-steddy lessons promote <key> --to <role>` or `--to walls`.
  `--text "<wording>"` replaces the rule text with a final wording.
- Commit the changed role card or walls file and the lessons file in step 5.

## 4. Metrics line

```text
agent-steddy metrics log --task "<task>" --size S|M|L --type new|feedback --verify-first-pass yes|no --roles <a>,<b> --agents <N> --exposed <N>
```

- `--type feedback` marks an owner round on earlier work, and `new` marks a fresh request.
- Use `--verify-first-pass yes` only when the first verification run passed.
- `--exposed` counts the defects the owner found in work you already delivered.
- The minutes come from the task clock.
  `--minutes` replaces the clock.
  With no clock and no `--minutes`, the row has no minutes.
- When the clock has run more than 480 minutes, the command refuses without `--minutes`: it exits 2, writes nothing and keeps the clock.
  480 minutes is a working day.
  The command refuses because the clock stayed open over a break.
  Run it again with `--minutes <active minutes>`, your honest estimate of the time you spent working on this task.
  The estimate is not the clock, and it is not a number that you picked to fit.
- Pass the real name in `--task`, what was done, unless you named the task earlier with `agent-steddy metrics start`.
  While the task still has its auto name (`auto <time>`, which the prompt hook gave it), the command refuses without `--task`.
  The command exits 2, writes nothing and keeps the clock.
  Run it again with `--task`.

## 5. Commit the record files by path

The record files are the paths `records.decisions`, `records.lessons` and `records.metrics` in `.claude/agent-steddy.json`, and any eval case that you added in step 3 under `records.evals`.
The defaults are `docs/agents/decisions.md`, `docs/agents/lessons.md` and `docs/agents/metrics.jsonl`.
A promotion in step 3 also changed a role card in `records.roles` or the walls file `records.walls` (`docs/agents/walls.md`).
Commit them by path.
Write out each path in the command:

```text
git add <a record file that is new, if any>
git commit -m "docs(agents): record <task>" -- docs/agents/decisions.md docs/agents/lessons.md docs/agents/metrics.jsonl
git status --short
```

Add a promoted role card or the walls file to the paths.
Use the paths the project's config names when they differ from the defaults.
The `git status --short` output must show no line for this task's files.

## 6. Merge

```text
agent-steddy record finish <branch>
```

The command runs in this order:

1. It refuses unless the branch exists, is not `workingBranch`, fast-forwards onto `workingBranch`, and the working tree is clean.
2. It switches to the branch, runs `verifyCommand` on it through a shell in the project root, and switches back.
3. When the command passes, it merges the branch with `git merge --ff-only` and deletes the branch.
4. It deletes the branch's resume note, when `agent-steddy pause` left one, and says so.

It never pushes.

- `--full` appends ` --full` to `verifyCommand`, for a verify script that checks everything when it gets that flag.
- The command refuses `--no-verify` when `verifyCommand` is set.
  With no `verifyCommand`, the command refuses unless you give `--no-verify`, because nothing else would prove the branch.
- When the verify command fails, `agent-steddy record finish` merges nothing and keeps the branch.
  It prints the last 40 lines of the output of the verify command.
- The command switches the checkout between branches.
  Do not let another agent work in the same checkout while the command runs.
- When the owner said that they will review the task first, skip this step.
  Name the branch in the report.
  The task is done, so clear its resume note with `agent-steddy resume --clear`.
- The command also deletes a resume note kept in the repo (`resume.folder`).
  When you committed that note, commit the deletion by path.

## 7. Release what the task started

Clearing the resume note is part of gate 7.
Step 6 did it.
With no merge, run `agent-steddy resume --clear`, so that a later session does not pick up a task that is done.

Stop the dev servers, simulators, headless browsers, watchers and background polls that this task started.
Check what still listens with `lsof -nP -iTCP -sTCP:LISTEN`.
Delete throwaway copies and temp folders, unless the report needs them as evidence.
Keep only what the owner asked to keep.
Say so in the report.

## 8. Report

The report to the owner has these parts, in English or in the owner's language:

1. What changed: the files, and the commit hash.
2. Evidence: the commands you ran with their results, and the screenshots you looked at.
3. The verification level you used, and why you chose that level.
4. What was not done, and why.
5. What the owner must do, such as review a branch or run a deploy the owner asked for.
6. The resources you released, and the ones you kept and why.

This skill never deploys, publishes or pushes.
A deploy, a publish or a push needs the owner's explicit ask for that exact action.

## Each week

When you run `agent-steddy metrics report` for the weekly look at the work, run `agent-steddy lessons check` with it.
`agent-steddy lessons check` lists the rules that are due and not yet promoted.
It lists the promoted rules that broke again and have no eval case.
It lists the rules with no When line and the Rule lines with no key.
Migrate both by adding the line or the key by hand.
It also lists the role cards that are due for pruning.

Act on each section:

- Promote what is due.
- Add the check and the case for a broken rule.
- Add the When lines.
- Give the old lines a key, or merge them.
- Retire what no longer holds.
- Merge or drop the pitfalls that the section names.

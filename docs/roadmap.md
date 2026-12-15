# Roadmap

Built step by step; each step ends with tests and a check by the owner before the next one starts.
A new session picks up at the first unticked step.

- [x] 1. Minimal plugin: manifest, one Bash guard (`git stash`), unit tests, `claude plugin validate`, and one live session that shows the hook firing.
- [x] 2. Project config file read by the hooks: working branch, verify command, agent allowlist and models, deploy commands to ask about or deny, write fences per agent.
- [x] 3. The remaining Bash guard rules (destructive git, recursive grep, `sed -i` without a backup suffix, reading secret files, deploys from a subagent), each with tests.
- [x] 4. Agent guard (allowlist and model), a write fence per agent type, and a stop check for the hand-back format.
- [x] 5. Tool timing, secret output scan, the per-prompt gate reminder, and the metrics and record scripts.
- [x] 6. The gates document, agent and role card templates, the brief template, and a `finish` skill.
- [x] 7. Architecture and flow diagrams in the README, and an example project the tests run against.
- [x] 8. Open-source audit (secrets, private names, git history), then publish when the owner says so.
- [x] 9. Learning loop automation (rule keys, repeat notice, lessons check and promote, the reminder line) and the single-agent-loop defaults in the method.
- [x] 10. Ideas from pstack: resume notes, rules for checks and lessons, the brief budget, auditor re-run commands, the hand-back status and metric verdicts.
- [x] 11. Method rules from pstack's principles, the premise nudge, pstack as a companion for engineering principles, and named metrics rows.
- [x] 12. Feedback memory: a When line and a From line on each rule and several rules per entry, `lessons find` (BM25) at gate 2, in the brief and in the prompt hook, a promoted rule recorded again flagged until it has an eval case, a new key refused when its closest rule is promoted, `lessons retire`, and lesson evals (`lessons eval` with seen and new cases, `--judge` through `claude -p`, `--bare`).
- [x] 13. The built-in rule `pipe-before-commit` and `agent-steddy guard`, which prints the Bash guard's verdict on a line so a check can be shown to fail on a recorded command; an eval Check finds the kit's own `agent-steddy` first on its PATH.
- [x] 14. Version 0.6.1: the Bash guard looks through package runners (`npx`, `bunx`, and `exec` and `dlx` of npm, pnpm and yarn), and a config pattern is unwrapped like a command.
- [x] 15. Version 0.7.0, from an audit of eight projects that used the kit for two weeks: fewer wrong denials, a write fence per worktree, a warning when the hooks do not run in a session or a stale copy of the command runs, a refusal of a new key that looks like a recorded rule, a resources check at SubagentStop and `guard --cases` taken from what projects wrote for themselves, a fill-in hand-back block, and a clock left open refused at log time.
- [x] 16. Version 0.8.0, walls not gates: the main session gets a meter line on each prompt and a short session description instead of the gates, a guided subagent gets the gates through `SubagentStart`, lessons are pulled through a lessons skill and can become a guard with `lessons promote --to guard`, and the hand-back check looks at facts only.

## Facts found on the way

- Agents shipped in a plugin ignore the `hooks`, `permissionMode` and `mcpServers` frontmatter fields (Claude Code docs, plugin components, checked 2026-10-29).
  A per-agent fence therefore lives in a plugin hook that reads `agent_type` from the hook input.
- Hook processes receive `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA` and `CLAUDE_PROJECT_DIR`; commands Claude runs through the Bash tool do not.
- Checked in a live Claude Code session on 2026-10-29 (a throwaway project, Haiku): the agent guard denied a type outside `agents.allowed`; a subagent's `Write` outside its fence was denied, so `agent_type` reaches file-writing tools; the stop check blocked a hand-back that missed its items exactly once, and the agent then finished.
- The Claude Code docs (plugins reference and hooks reference, checked 2026-10-29) say that the `bin/` folder of a plugin is on the Bash tool's `PATH` while the plugin is enabled, and that claude.ai and Cowork do not install a plugin that has a top-level `bin/` folder.
  The kit therefore installs in Claude Code only.
- Because the Bash tool gets none of those variables, the `agent-steddy` command finds the project from its working directory, and hook state outside a git repo (kept under `CLAUDE_PLUGIN_DATA`) is out of its reach.
- The `PostToolUse` input has an optional `duration_ms` that leaves out the wait for a permission prompt and for `PreToolUse` hooks, so the timing hook prefers it to the time between its own two hooks.
  `PostToolUseFailure` has `error`, `is_interrupt` and an optional `duration_ms`, no `tool_response`, and takes `additionalContext` only as output.
- `updatedToolOutput` is a `PostToolUse` output.
  It must match the tool's output shape or the original output is used, and it changes only what Claude sees; telemetry captures the original output.
- A `UserPromptSubmit` hook that reaches its timeout has its `additionalContext` discarded.
- Not yet checked in a live session: that Claude Code applies the redacted Bash output of the secret scan, and that the prompt hook's context reaches the agent.
  Step 5 is verified by unit tests and `claude plugin validate` only.
- Checked in a live Claude Code session on 2026-10-29 (Haiku, a throwaway git repo): the gate reminder reached the agent as prompt context; `agent-steddy` from the plugin's `bin/` ran from the Bash tool; a fake AWS key printed by `echo` reached the agent only as `[REDACTED:aws-access-key-id]`, and the timing log stored the redacted command; the prompt hook started the task clock.
- Decided 2026-10-29: task clocks need a git repo; outside one, `metrics log --task --minutes` still works, and no state folder is added to the project.
- Checked in a live Claude Code session on 2026-10-29 (Haiku): the plugin skills load as `agent-steddy:gates` and `agent-steddy:finish`, and the gates description is enough for the agent to say what the skill covers.
- Decided 2026-10-29: the two diagrams in `docs/diagrams/` are drawn from the JSON specs beside them.
  Change the JSON and redraw, never the SVG by hand; `tests/test_diagrams.py` keeps each spec, its SVG and the README alt text equal.
- Decided 2026-12-15: one diagram, `docs/diagrams/architecture.json`, drawn in the liveview style of the farm dashboards. It replaces the flow diagram, and the reference page tells the flow in text.
- Decided 2026-10-29: `examples/acme` is the config, four agents and their role cards, with no product code and no Makefile.
  Its demo deny rule uses a made-up command (`acme-cli config push`), and `tests/test_example_project.py` runs the real hooks and the command against it.
- Checked 2026-10-30 for step 8: the repo is its own marketplace.
  `.claude-plugin/marketplace.json` lists the one plugin with `"source": "./"`, which the Claude Code docs (plugin marketplaces) allow, and the entry name equals the `name` in `plugin.json`.
  With Claude Code 2.1.314, `claude plugin validate .` and `claude plugin validate .claude-plugin/marketplace.json` both pass; the first only warns that the plugin has no icon, which is optional.
  A live `marketplace add` and `install` from GitHub is not checked yet; it needs the repository to exist.
- Checked 2026-10-30 in a live Claude Code session (Haiku, a throwaway copy of `examples/acme`, no `--plugin-dir`): the plugin was installed from a fresh clone of the repo with `claude plugin marketplace add <clone> --scope project` and `claude plugin install agent-steddy@agent-steddy --scope project`.
  The config rule denied `acme-cli config push`, the built-in rule denied `git stash`, and `agent-steddy` ran from the Bash `PATH` and wrote the decision to the project's `docs/agents/decisions.md`.
  `marketplace add` refuses a `file://` URL, and a remote served over plain HTTP fails because Claude Code clones it shallow.
  `claude plugin uninstall` leaves the copy under `~/.claude/plugins/cache/`.
- Checked 2026-10-30 after the first push: `claude plugin marketplace add DalatHappyFarm/agent-steddy --scope project` and `claude plugin install agent-steddy@agent-steddy --scope project` installed the plugin from GitHub into a throwaway copy of `examples/acme`.
  A live Claude Code session (Haiku) loaded it from `~/.claude/plugins/cache/agent-steddy/agent-steddy/0.1.0` and gave the same four results as the local install check.
- Checked 2026-10-30: the first CI run passed every job, the tests on Ubuntu and macOS with Python 3.9 and 3.13, and ruff.
  It is the first run of the tests on Linux.
- Checked 2026-10-30: gitleaks 8.30.1 finds nothing in the history (`gitleaks git .`) or in the files (`gitleaks dir .`).
  Python folds `"a" + "b"` into one string when it compiles, so a `__pycache__` folder holds the synthetic test keys whole; `.gitleaks.toml` skips those git-ignored folders and `.gitleaksignore` holds the one old finding in the history.
- Checked 2026-10-30: the unit tests pass on Python 3.9.6 and 3.14 on macOS.
  They use no macOS-only tool: every test repo is made with `git init -b` and an explicit `-c user.name` identity, so they do not read the machine's git config.
  Linux has not been run locally; `.github/workflows/test.yml` runs the tests on Ubuntu and macOS with Python 3.9 and 3.13, and ruff 0.8.4 once.
- Decided 2026-10-30 for step 9: the learning loop is commands plus judgment.
  A rule other than `none` needs a key (a lowercase slug, at most 40 characters), the count that makes a rule due is the constant 2 in `scripts/lessons.py` and not a config key, and the refusals that ask for another key or target exit 2.
  The commands pick nothing that is a judgment: which target (a role card, the walls file, a check as well) and the final wording stay with the person or the agent.
  The method also says the main session is the loop and a role becomes a subagent only when it earns it, with the docs writer as the first fold candidate; the token cost of folding a cheaper-model agent is a trade-off to measure, not a measured number.
- Checked 2026-10-30 for step 9: the unit tests (307) pass on Python 3.9 and 3.14, and the example project runs the whole loop end to end on a temporary copy: two lessons with one key, the notice, the reminder line, `lessons promote` into an Acme role card, and `lessons check` with nothing due.
- Checked 2026-10-30 in four live Claude Code sessions (Haiku, `--plugin-dir`, a throwaway copy of `examples/acme`): `record lesson` with no key wrote nothing and exited 2; with `--key` it wrote the entry, and the second entry with the same key printed the notice and the promote command.
  A new session quoted the reminder line `Learning loop: 1 rule(s) seen twice and not promoted (stage-by-path); run agent-steddy lessons check.` from its prompt context.
  `lessons promote stage-by-path --to web` replaced the placeholder in the Pitfalls of `web.md` and marked both Rule lines, `lessons check` then showed nothing due, and the next session found no reminder line.
  Not checked: that an agent promotes a due rule on its own; in these sessions the prompt told it to.
- Checked 2026-10-30 against the Claude Code hooks reference (https://code.claude.com/docs/en/hooks) for step 10: `SessionStart` has the sources `startup`, `resume`, `clear`, `compact` and `fork` (the docs give no version for `compact` or `fork`), and a hook with no matcher runs for all of them.
  It accepts `hookSpecificOutput.additionalContext` with `hookEventName` set to `SessionStart`, which "adds context for Claude" at the start of the conversation, before the first prompt; plain stdout is added as context too, and the event has no blocking or decision control.
  The docs say it runs on every session, so a hook must be fast; the default timeout of a command hook is 600 seconds, and the kit sets 5.
- Checked 2026-10-30 in live Claude Code sessions (Haiku, `--plugin-dir`, a throwaway copy of `examples/acme` on a branch `feat/pricing`): `pause` saved the note under `.git/agent-steddy/resume/feat__pricing.md`, and a new session quoted `Resume note for feat/pricing from 2026-10-30 14:40: run agent-steddy resume before you start.` from its context.
  After one more commit, `resume` printed the note and listed that commit under "Since the note"; after `resume --clear` the next session found no line.
  A `/compact` in a resumed session (42,436 tokens down to 8,536) fired `SessionStart:compact`, and the hook returned the same line right after the compaction; `SessionStart:resume` returned it when the session was resumed.
  On a copy of a real project's metrics file, the verdicts called a large drop in the median minutes of L tasks inconclusive, because neither week had 5 such tasks, and a first-pass share that moved by one point no measurable difference.
- Decided 2026-10-30 for step 10: a resume note is a claim, so `resume` ends with the reminder to check Done against git and the verify command, and the note stores the full HEAD hash, which is what `git log <head>..HEAD` needs.
  The date has the time, since two pauses of one day differ.
  The notes live in the git common dir (shared by the worktrees) or in `resume.folder`; the kit commits neither, and `record finish` leaves the deletion of a committed note to the person, since it never commits.
  A note kept in the repo does not make the tree dirty for `record finish`, or no in-repo note could ever be merged.
  `feat/x` and `feat__x` map to one file name; the `Branch:` line of the note decides which branch it belongs to, so the other branch sees no note.
  `pause` refuses a value that matches a pattern of the secret output scan, naming the pattern and never the value, since a note kept in the repo can be committed and shared.
- Decided 2026-10-30 for step 10: the hand-back status is a default `handback.required` item, `\b(?:PASS|ISSUES|BLOCKED)\b`, the first of the list.
  The words are whole and in capitals, like the level pattern next to it (`\bL[0-5]\b`), so `PASSWORD` and `passed` do not count.
  This changes the default for a project that opted in with `handback.agents` and left `handback.required` out: its agents are now blocked once until their hand-back has a status word; a project that sets its own `handback.required` list is not affected.
- Decided 2026-10-30 for step 10: the metric verdicts compare the last two weeks that have tasks among the weeks the report shows, minutes by size and the first-pass share, with the two constants `MIN_TASKS` (5) and `IQR_SHARE` (0.5) in `scripts/metrics.py`.
  Equal medians are never a difference, which the written rule leaves open when the interquartile range is 0.
  For the share, which is one number per week, the share itself stands where the median stands: the median of a column of 0 and 1 is only 0, 0.5 or 1, and it would call a move from 50% to 60% of 10 tasks better because the median flipped.
  The tests pin both readings of the rule on sample numbers computed with `statistics`; none of it was checked against a real project's metrics file.
- Fixed 2026-10-30 in 0.3.1: a turn that only delivers a background task's notification fires `UserPromptSubmit` too, with a prompt that starts with `<task-notification>` and no other field that tells it apart (captured in a live session with a hook that logged its input), so the gate reminder started a task clock with no prompt behind it once `metrics log` had closed the last one.
  The reminder now starts no clock on such a turn; the new test failed on the old hook and passes on the fix, and in a live session (Haiku, `--plugin-dir`) a notification that arrived after `metrics log` left no pending task.
- Checked 2026-10-30 against the Claude Code hooks reference (https://code.claude.com/docs/en/hooks) for step 11: "when an event fires, its matching hooks run in parallel", and "when several hooks return `additionalContext` for the same event, Claude receives all of the values"; the 10,000 character cap is measured on each string on its own.
  `PostToolUseFailure` takes `hookSpecificOutput.additionalContext` ("string added to Claude's context alongside the error"), and its input has the common fields `session_id` and, in a subagent, `agent_id` and `agent_type`.
  So the secret scan and the timing hook, which both run on `PostToolUseFailure`, each print their own note and need no coordination; the docs say nothing about the order of the values.
- Decided 2026-10-30 for step 11: the premise nudge counts the failures of one normalized command by one session and one agent, newest first, until a success; the threshold is the constant `PREMISE_FAILS` (2) in `scripts/tool_timing.py`, and the hook reads only the last 256 KB of the timing log.
  It counts failures, not premises, so it can be wrong about a command that fails for a new reason each time; the text says "if the fixes rest on one premise" for that reason.
  Verified by unit tests and the hook process only; not checked in a live Claude Code session yet.
- Checked 2026-10-30 with the GitHub API: `backnotprop/pstack` is MIT licensed and has 24 skills named `principle-*`, which are the names the `Principles:` lines of the role cards use; `tests/test_docs_consistency.py` keeps a copy of the list and checks the cards against it.
  `npx skills add backnotprop/pstack` was not run, and whether an agent loads the principle skills at gate 2 is not checked in a live session.
- Decided 2026-10-30 for step 11: a role card names its principles on one `Principles:` line under Standards, by name and without links, so a copy in a project resolves; the kit does not depend on pstack and the line is deleted when a project has no principle skills.
  The orchestrator card gets one too (`never-block-on-the-human`, `guard-the-context-window`, the two delegation principles), so every card has the shape of the template.
- Decided 2026-10-30 for step 11: `metrics log` refuses a row whose pending task still has its auto name when `--task` is missing or empty.
  The first project that tried the kit logged a row named `auto <time>`, because its agent ran `metrics log` without `--task` and the kit only printed a note after it had written the row.
  The refusal exits 2 like the other refusals that ask for another input, writes nothing and keeps the clock, so the same clock logs once the task is named, with `--task` or earlier with `metrics start`.
  A project with no clock and no `--task` keeps the older refusal, exit 1, and rows that were already logged under an auto name are left as they are.
  Verified by unit tests, the command run as the Bash tool runs it, and the example project; not checked in a live session yet.
- Checked 2026-10-30 for step 11 in a live Claude Code session (Haiku, `--plugin-dir`, a throwaway copy of `examples/acme`): `ls no-such-file.txt` failed, `echo between` ran, and the second failure of the same `ls` brought the line `This command failed 2 times in a row in this session. If the fixes between the runs rest on one premise, stop: write that premise as one sentence and test it before the next fix (gates skill, attack the premise).` into the agent's context; the first failure brought nothing.
  In the same session `metrics log` without `--task` exited 2 with the pending task's auto name in the message and wrote nothing, and the same command with `--task "premise check"` wrote the only row of the metrics file.
- Found 2026-11-05 for step 12, with the kit's own parser on the lessons files of three real projects: 32 entries and 28 keys, 4 keys promoted and 25 used once; in the largest, 15 of 18 keys were used once and never promoted, so they lived only in a lessons file that grew to 121 lines in six days, and gate 2 had no command to find them.
  In that project a rule promoted to the walls file broke again five days later and was recorded under a new key; `closest()` ranked the promoted rule first (0.255, under the 0.45 look-alike line) but printed it only when the key was missing.
  On a copy, recording the same failure under the promoted key printed nothing either: the repeat notice, the nudge and `lessons check` all left promoted keys out.
- Probed 2026-11-05 on that file with a stdlib BM25: whole task retros as documents never ranked the rule in the top three, one document per rule did not either, and one per rule with a When line written as the situation ranked it second and third for two queries in the words of the moment.
  So the unit is the rule with its When line, and the When line is required.
- Decided 2026-11-05 for step 12: the lessons file stays Markdown and the source of truth, since it diffs, merges across parallel worktrees and is read by people; a derived and git-ignored SQLite FTS5 index is the upgrade path if a file grows to thousands of rules.
  `find` indexes one document per key (its words, rule texts and When lines), with `K1` 1.5 and `B` 0.75 and a crude stem; the prompt hook adds at most three rules that share two terms with the prompt, so a short prompt adds nothing.
  A new key is refused only when its closest rule is promoted, not on every new key, so the refusal stays rare enough to be read; a rule broken after its promotion leaves the list once an eval case names its key, the record of the check the method asks for.
- Checked 2026-11-05 on a copy of that real lessons file, cut back to the day before the repeat: the repeat's rule under its new key was refused with exit 2, naming the promoted rule and its walls file; under the promoted key it was written with the break notice, and `lessons check --quiet` then printed `Learning loop: 1 rule(s) broken after promotion (test-exit-status); run agent-steddy lessons check.`
  `lessons find` with the moment-of-action query ranked that rule first once it had a When line, and the task name alone matched nothing.
  A prompt about running the eval brought only that rule into the prompt hook's lines once the quantifiers and question words joined the stop words; before, a rule that shared only `run` and `every` came third.
  The hook took 133 ms a run (five runs, timed in Python, the interpreter start included), against its 5 second limit.
- Checked 2026-11-05 in a live Claude Code session (Claude Code 2.1.318, Haiku, `--plugin-dir`, a throwaway copy of `examples/acme` with one recorded rule): the agent quoted the line `Lessons that may apply to this prompt (agent-steddy lessons find; ...)` and the rule's two lines from its context.
- Checked 2026-11-05: `claude -p --tools "" --no-session-persistence --setting-sources "" --strict-mcp-config` answers with an OAuth login; `--bare` was not used, since it reads only an API key.
- Checked 2026-11-05 with `lessons eval --judge --model haiku` on the copy, one seen and one new case for the exit status rule: the first run failed the new case because Haiku wrote that it would look at the directory instead of writing the target, so the answering call now starts with a line that it has no tools; two runs after that passed both cases.
  Two runs with no walls and no lessons passed both cases too: a short clean prompt does not reproduce a failure that came from a long session, so these cases guard against a regression and do not show the lesson works.
  That is why `--bare` exists and the config reference says a rule like this needs a machine check.
- Seen 2026-11-05 while committing step 12: `python3 -I -m unittest ... | tail -1 && git commit ...` committed after the test printed `FAILED`, because the pipe gave `tail`'s status, the same failure as the rule above; the committed tree was then tested on its own in a worktree (444 tests, exit 0).
  A built-in Bash rule for a check piped into another command before a commit became step 13.
- Not checked yet: that an agent writes good When lines and runs `lessons find` at gate 2 on its own, and a judged case on a rule of judgment (wording, design) where a model has a steady bias; the diagram does not show the recall lines of the gate reminder yet.
- Decided 2026-11-05 for step 13: `pipe-before-commit` denies a pipeline chained with `&&` to a later `git commit` in one `&&` chain, unless `set ... pipefail` came before it in the line or the `-c` shell was started with it.
  It reads the separators, so `split` became `pieces`, which keeps the text that ends each command, and every built-in rule test now takes the line as well as the commands.
  It does not look at what the pipeline runs, so `git log | head && git commit` is denied too; the reason names the fix, and an agent rewrites the line.
  `agent-steddy guard` is a top-level command because it reads the project config like the hook and has no records to write.
- Checked 2026-11-05 for step 13, the check on the recorded failures: `agent-steddy guard ... --expect deny` exited 0 with `deny: [pipe-before-commit] ...` for the two piped commits a real project recorded (go test into tail, vitest into tail, each rebuilt from the lessons) and for the line that committed step 12 after a FAILED test.
  The form that project recorded last, `$?` read after a `$(date)` on the same line, is allowed (exit 1 with `--expect deny`): the rule does not cover it, and that lesson stays prose.
- Checked 2026-11-05 in a live Claude Code session (Claude Code 2.1.318, Haiku, `--plugin-dir`, a throwaway repo, `--permission-mode bypassPermissions`): `false | tail -1 && git commit --allow-empty -m piped` came back as the hook's `[pipe-before-commit]` reason, and `git log` showed only the first commit.
- Found 2026-11-06 moving a real project onto the kit: its old guard listed `npx supabase ...` and `npx eas ...` next to the plain forms, and the kit did not look through `npx`, `pnpm exec` or `pnpm dlx`, so with only `wrangler deploy` in `askFromSubagent` the 0.6.0 guard allowed `npx wrangler deploy` from a subagent.
  The project listed the `npx` forms in its config as a stopgap, which became step 14.
- Decided 2026-11-06 for step 14: runners are wrappers, so every built-in rule and every config pattern sees through them; a pattern is unwrapped too, so a project's old `npx ...` stopgap keeps matching and now also matches the plain form.
  Package scripts (`npm run`) and a tool run by name through the manager (`pnpm wrangler`) stay out: `pnpm deploy` is a pnpm command, so the name alone cannot tell them apart.
- Found 2026-11-13 for step 15, in an audit of eight projects that used the kit from 2026-10-30 to 2026-11-13: their lessons and metrics files, the local timing logs and the session transcripts, every number counted by a script.
  In two projects the plugin was installed and enabled, but the owner installed it inside a running session and kept working in that session; the `UserPromptSubmit` hook fired 0 times, no local state was written, no command was denied, and nothing said so.
  One of them logged 2 metrics rows for 71 prompts and a task clock of 3403 minutes.
  The Bash guard denied 56 commands, 33 of them wrongly: 25 of 27 `secret-read` denials were a sourced env file followed by an echo of the exit status, `cut -d= -f1` or `rg -c` and `rg -q` on an env file, and the others `git stash list`, `git add -A <paths>` and `env | rg -c`.
  Outside the project the kit was built in, the lessons files held 89 keys, 4 of them seen twice and 5 promoted; one rule (a pipeline before a commit) was recorded in three projects under three keys, which a loop per project cannot see.
  A project listed every write fence prefix again for each worktree, 59 entries for 4 agents, and a worktree outside the project could not be fenced at all.
  Agents that met a session without the command on `PATH` called it through the plugin cache path and kept that path; one project ran the 0.3.1 command on a day its hooks ran 0.6.1.
  Of 143 metrics rows with minutes, 4 were over 600 (a clock left open across nights) and 17 at 2 or less; the weekly table showed means, and the verdicts reached no conclusion in any project.
  Two projects wrote the same SubagentStop check for dev ports still listening and the same script that runs recorded command lines through `agent-steddy guard --expect` in their verify command.
  Hand-backs were blocked 32 times for a missing item: the status 13 times, the resources line 11, the verification level 5 and the retro 3.
  The gates skill was loaded 0 times in three of the projects; the agents worked from the one-line reminder of the prompt hook.
- Checked 2026-11-13 for step 15 in a live Claude Code session (Claude Code 2.1.323, Haiku, `--plugin-dir`, a throwaway copy of `examples/acme`): `CLAUDE_CODE_SESSION_ID` in the Bash tool equals the `session_id` of the init event and of the hook input, also in a subagent, so the Bash `PreToolUse` hook writes one marker per session and the command looks it up.
  Run with an unknown session id the command printed the no-hooks warning on stderr and exited 0; a copy at another path set to 0.3.1 printed the version warning.
- Decided 2026-11-13 for step 15: a new key is refused when the closest recorded rule that is not retired scores `NEAR` (0.38) or more, or `PROMOTED_NEAR` (0.30) or more when that rule is promoted; the score is the cosine of the search terms of the rule with its When line.
  On five real lessons files, six pairs of one rule under two keys scored 0.39 to 0.59, and the repeat of a promoted rule from step 12 scored 0.367; replayed in date order, 5 of 199 new keys would have been refused, against 35 of 199 with no floor for promoted rules.
  A repeat in other words for another situation still passes, and `lessons retire --by` does not carry a count to its successor, so `lessons check` does not list look-alike keys yet.
- Checked 2026-11-13 for step 15 in a live Claude Code session on the merged 0.7.0 (Claude Code 2.1.323, Haiku, `--plugin-dir`, a throwaway copy of `examples/acme`): `metrics selftest` printed `hooks live in this session: yes, version 0.7.0`; `git stash list`, `env | rg -c "^HOME="` and `git add -A README.md` ran; `git stash` and `printenv` came back denied with the new reasons; `agent-steddy guard --cases` printed `guard cases: 10 passed, 0 failed`.
- Not done after step 15: a lessons layer shared across projects, since the same rule was learned again in three of them; a shorter gates skill, since the reminder is what agents read; and a `lessons check` list of look-alike keys, which needs `retire --by` to carry counts.
- Checked 2026-12-14 in the Claude Code docs: a `SubagentStart` hook exists, its input has `agent_id` and `agent_type` (a plugin's agent is `plugin:name`), it returns `hookSpecificOutput.additionalContext` with `hookEventName` `SubagentStart`, it cannot block, and one hook can add at most 10,000 characters.
  Claude Code lists the name and description of every skill and loads the body on demand; an agent file can preload skills with `skills:` and keep a memory with `memory: project|user|local`; `CLAUDE.md` takes `@path` imports.
  A plugin cannot ship permission rules, and the native `Bash(...)` rules do not unwrap `npx` or `bash -c` and are not a security boundary, so the kit's own guard stays.
  The model never sees the size of its own context, and the hook input carries `transcript_path`, whose last assistant entry has the token usage.
- Decided 2026-12-14 for step 16: a FreeHand finding is that a preset workflow helps a weaker model and holds a frontier model back, so the walls stay (every guard hook, the secret scan, the ports check, `record finish` running the verify command) and the gates leave the main session by default.
  The owner chose: a meter for the main session, since facts help any model; guided subagents through `SubagentStart`, since they run on weaker models; lessons pulled through a skill and promotable to a guard, since a rule that repeats is better enforced by a hook than by text; and a hand-back check of facts only.
  The old behavior stays as opt-in keys (`reminder.enabled`, `recall.prompt`, `handback.required`).
  The native permission rules are not used, because they are not a boundary.
- Checked 2026-12-14 for the per-turn meter, in live Claude Code 2.1.346 sessions: `PostToolBatch` fires once after each model turn that called tools (one event for four parallel calls, one for each of four sequential turns), and its `hookSpecificOutput.additionalContext` (`hookEventName` `PostToolBatch`) reaches the model.
  Its input has `context_window` (`{"context_window_size": 1000000}`), `cwd`, `effort`, `hook_event_name`, `model`, `permission_mode`, `prompt_id`, `session_id`, `tool_calls` (each with `tool_name`, `tool_input`, `tool_use_id` and `tool_response`) and `transcript_path`.
  In a subagent (Haiku, a general-purpose agent that ran one Bash command) the input also has `agent_id` and `agent_type`, and `transcript_path` is still the main session's file, so `turn_meter.py` skips on `agent_id`.

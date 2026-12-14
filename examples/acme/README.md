# Acme example project

A made-up company, to show what a project that adopts agent-steddy looks like.
The tests in `tests/test_example_project.py` run the real hook scripts and the `agent-steddy` command against it.
It has no product code, only the files that the kit reads and writes.

| Path | What it is |
| --- | --- |
| `.claude/agent-steddy.json` | The project config, see the [config reference](../../docs/config.md). |
| `.claude/agents/` | Four agents filled in from the [templates](../../templates/README.md): `acme-web`, `acme-auditor`, `acme-verifier` and `acme-docs`. |
| `docs/agents/roles/` | One role card for each agent. |
| `docs/agents/guard-cases.txt` | The [guard cases](../../docs/config.md#guard-cases): command lines with the verdict the Bash guard must give each, including the project's deny rule, a built-in rule and an `@acme-web` case; `agent-steddy guard --cases` runs them. |
| `docs/agents/evals/` | One [lesson eval](../../docs/config.md#lesson-evals) case: a task the agent has not met, for the rule `commit-by-path`, judged by a model against its criteria. |

The config sets these rules:

- Only agent types that match `acme-*` start, and each runs on the model its file names: `sonnet`, except `acme-docs` on `haiku`.
- `acme-auditor` writes only under `docs/reviews/`.
- The config lists no `handback.required` item, so the text of a hand-back is not checked.
  Each agent file still ends with the four line hand-back block (status, verification level, resources and retro), a frame that helps a weaker model.
- An `acme-*` agent that stops while something listens on port 4310 (the dev server) or on 9330 to 9339 (the headless browser) is blocked once, since `handback.agents` is `["acme-*"]`; `resources.hint` tells it what to stop.
- `git push`, `make deploy` and `make deploy-web` need the owner's confirmation when a subagent runs them, `npm publish` and `pnpm publish` always do, and `acme-cli config push` is denied.
- The resume notes of `agent-steddy pause` stay in the local state, since `resume.folder` is `null`; set it to a folder such as `docs/agents/resume` to keep them in the repo.
- The premise nudge stays on: `nudges.premise` is `true`, which is the default, so a command that fails twice in a row in a session gets the line that says to test the premise.
- The main session runs on the defaults: `reminder.enabled` and `recall.prompt` are `false`, so the prompt hook adds only the meter line (`meter.enabled`, `true` by default).
  Set `reminder.enabled` and `recall.prompt` to `true` to guide the main session with the gates and the recorded rules that match the prompt.
- Every `acme-*` subagent starts with the seven gates in its context, since `guided.agents` is `["*"]` by default; the built-in `Explore` and `Plan` agents get nothing.
- The records go to `docs/agents/`, which does not exist until the first `agent-steddy record` or `agent-steddy metrics log` creates it; a rule promoted with `agent-steddy lessons promote` goes into a card of `docs/agents/roles/`, or into `docs/agents/walls.md` with `--to walls`.

The config names `make verify` as the verify command; the example has no Makefile because it has no product code.
To try it, copy this folder somewhere else, make the copy a git repo, and start `claude --plugin-dir <path to agent-steddy>` in it.

# Brief

Use this brief for every subagent.
Pick the agent type first.
The agent file already carries the walls, the branch and commit rules, the verification rule, resource release and the hand-back format.
So the brief adds only what is specific to this task.
Fill in the angle brackets, and delete nothing that applies.

```text
Branch: <branch> (stay on it).
Task: <one paragraph: the goal>.
Why: <the owner's intent, in one line>.
Scope: only <paths>.
<Another agent | I> is working on <paths> at the same time, so do not touch them.
Owner decisions already made: <list>.
Open questions: decide them by the project's principles, and log each one.
Read narrowly: <the sections or files that matter>.
Lessons that apply: <the lines of `agent-steddy lessons find "<this unit's task>"` that fit, or none>.
Budget: read at most <N> files; hand back at most <M> lines, and list every file you read.

Done means:
- <criterion 1, for example: the verify command passes>
- <criterion 2>
Verify at: <L0 to L5> (<why this level>).
Screens or pages to check: <list, or none>.

Hand back in English, starting with these four lines, filled in (pick one status), then the detail.
Only your last message reaches the orchestrator, so put the whole hand-back in that message:
Status: PASS | ISSUES | BLOCKED
Verification: L<0-5>, <what you ran and what you saw>
Resources: <released, or kept and why>
Retro: worked <...> / exposed <...> / rule <...>
```

The hand-back block is the last thing in the brief.
Each agent file ends with the same four lines.
Leave the block as it is, because the agent fills it in.
The hand-back starts with the filled block and then carries: files changed; commit hash; evidence; decisions; what was not done and why.
The status is `PASS` when the agent met and verified every Done item.
The status is `ISSUES` when the agent delivered the work, but something fails, the agent could not verify something, or the agent left something out.
The status is `BLOCKED` when the agent could not finish.
The orchestrator reads that word first.
The kit's `stop_check` hook checks the dev ports of `resources.ports` and the items of `handback.required`, for the agent types in `handback.agents`.
The `handback.required` list is empty by default.
To check a status (`PASS`, `ISSUES` or `BLOCKED`), a verification level and a retro line, list them in `handback.required`.
The config reference has the three items under Guided hand-back.
Each line of the block carries the words that its item looks for.
This holds for the three items and for the `resources` item of the example config.
So a hand-back that fills in the block passes the check on the first try.
A blocked hand-back costs the agent an extra turn.

Notes for the orchestrator:

- Pick the budget yourself before you start the agent, because the kit has no measured default.
  Set N from the files that the agent must read to do the task right.
  Set M from the lines of the hand-back that you will really read.
  Start from your last similar task.
  Change the numbers when an agent runs over, or leaves out what you needed.
- Do not repeat in the brief a wall that a hook already denies.
- Run `agent-steddy lessons find` with the unit's task in plain words, and paste the rules that fit.
  A subagent does not see the prompt hook's lessons, and the lessons file is too long to send whole.
- The orchestrator owns the task clock: subagents do not run `agent-steddy metrics start` or `metrics log`.
- The orchestrator normally runs `agent-steddy record finish` itself, so a subagent does not merge.
- Check the evidence in the hand-back yourself; a report can be wrong while it sounds precise.

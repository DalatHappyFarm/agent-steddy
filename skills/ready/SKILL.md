---
name: ready
description: Give a project one command that an agent runs alone to check its own work, and judge what that command is worth. Run agent-steddy ready audit to see the gate, what it runs, whether the guide names it, whether any test touches a real database, and the tier 1 verdict. Use it when a project starts, when record finish refuses a branch because the project has no verifyCommand, when someone asks to add tests or CI, and before you trust a green run.
---

# Ready

`record finish` refuses a branch when the project has no `verifyCommand`, because then nothing proves the branch.
This page is how a project gets that command, and how you judge what it is worth.

A green run is worth only what the check behind it is worth.
The quality of that check decides how much work a person can hand to an agent.

## The four tiers

Stop at the first tier that fits the project. Do not build a higher tier without a named risk.

| Tier | What it adds | Build it when |
| --- | --- | --- |
| 1. The gate | one command: format, lint, types, test. Named in the project guide | always, no exception |
| 2. Integration | a real database or a real service, with the schema the code expects | the app writes to a database, or calls a service it does not own |
| 3. E2E | a browser suite, seeded data, the app starts itself | the project has a user journey that must not break |
| 4. Heavy | property-based tests, mutation testing, and TLA+ | the code handles money, permissions, dates, or shared state |

Tier 1 is cheap and pays at once.
Tier 4 is costly, so it needs a named risk, not a wish.

### Tier 2 is not optional for an app that writes to a database

A mocked database answers whatever the test tells it to answer. It proves nothing about the real one.
Count the test files that mock the database and the ones that touch a real one. A ratio near zero is the largest hole in most projects.

Four kinds of fault only a real database finds:

- A query that is not valid SQL, or a column the migration never created.
- A constraint that the schema file declares and the database does not have.
- A transaction, a row lock or a guarded write that does not do what the code assumes.
- A date written in one timezone and read in another.

The third one is the reason to build this tier even when the first two look covered.
Measured on a payment service. Removing the row lock from one update made two concurrent payments read the same old expiry. The customer paid for 60 days and received 30.
The unit suite stayed green, 1202 passed. The integration test said `expected 2026-03-01, received 2026-01-30`.

Build it on a throwaway database, not on a developer's own.
A copy-on-write branch of a hosted Postgres, or an in-process Postgres, costs seconds to create.
Push the schema onto it in a global setup, and truncate every table between tests.
Keep the integration suite out of the gate: it needs the network, so the gate would stop being hermetic. Give it its own command and run it in CI.

## 1. Audit first. Change nothing yet

```bash
agent-steddy ready audit [<path> ...]
```

It prints the gate command and the steps that command runs.
It also prints the test counts and the tier 1 verdict. It says whether the guide names the command, whether the e2e suite starts the app itself, and whether the lint config switches a category off. It also counts the test files that mock the database against the ones that touch a real one.

Do not trust it alone.
Open `package.json`, the `Makefile` or `pyproject.toml` and confirm what you are about to change.

Then answer six questions about the check the project already has.

1. Does it run in one step? No manual login, and no service a person must start.
2. Does it say pass or fail, with no output to interpret?
3. Does a failure name the cause? "Expected total 40, got 45" beats "Test failed".
4. Is it deterministic? A flaky test lets an agent pass by running it again.
5. Is it fast enough to run many times?
6. Does it pass on a machine with no `.env` and no local secrets?

A check that fails one of the six is not usable by an agent, even when the tests are correct.

Question 6 needs a real run, not a guess.
Blank the variable and run the suite, for example `AUTH_SECRET= pnpm test`.
Vitest and Jest load the developer's `.env` on their own.
A suite can therefore pass on a laptop and fail on every other machine.
The fix is a fixed test environment in the test config, not a secret in CI.

### Look inside the tools, not only at their names

The audit reports that a lint step exists. It does not report what that step checks.
Open the linter configuration and read the severity of the categories.
A config with `"correctness": "off"`, or an ESLint config that extends nothing, gives a green gate that proves very little.
Measure the cost of turning a category on before you promise a number.
Run the linter with the category on, and count what it finds.

### Check your own counting

Report what the tool printed, not what your filter counted.
A regex such as `error [a-z]+\(` silently drops a rule family whose name holds digits.
Run the tool twice, once with the whole output and once with the filter, and compare the totals.
A wrong count turns into a wrong decision, and the owner acts on it.

## 2. Propose, then wait

Give the owner a short list, ranked by value divided by effort, with a one-line reason for each item.
Name the files you will change.
Write nothing yet. Wait for the answer.

Rank by this order, unless the project says otherwise.

1. Write the existing check command into the project guide and into `verifyCommand`.
2. Add the missing gate, or add the step the gate skips.
3. Add CI that runs the same gate command, where the agent cannot reach it.
4. Give the test suite a fixed environment, so it needs no `.env`.
5. Add integration tests on a throwaway database, where the app writes money.
6. Add a property-based test where the code computes money.
7. Add mutation testing on the money code, with the score as a ratchet.
7. Make the e2e suite start the app itself.

Do not propose a permission rule that denies edits to the test folders.
It blocks the agent from writing tests, which it must do every day.
It also guards a failure that the history may not show.
Measure before you propose it: count the commits that touch a test file, and the ones that remove an assertion or add a skip.
This page rests on a measurement of two projects. Of their 440 commits, 161 touch a test file, and 0 weaken a test to make it pass.
A line-counting detector of such commits flagged 6 and was wrong all 6 times, so its precision was 0 percent.
Mutation testing covers the same risk with evidence instead of a guess. Use it.

## 3. Apply what the owner picked

Copy the shape the project already uses. Do not invent a new one.

- Reuse what the project has. Add a step to the gate before you write a new script.
- Run the gate once after the change, and paste the real output. A gate you did not run is not a gate.
- Keep the gate under a minute where you can. Move the slow suite to CI.
- Set `verifyCommand` in the project config, so `record finish` can prove a branch.

### Prove that a test can fail

A green test has two causes: the code is right, or the test checks nothing.
The result looks the same, so you must break the code to tell them apart.

For a new test of non-trivial logic, break the code once by hand, watch the test go red, then put the code back.
Paste the failure in the report. A test you never saw fail is not yet a test.

This is not a formality.
A property test file once passed while two of its properties failed.
The cause: `fc.assert` of fast-check returns a Promise, and nobody awaited it.
Only the hand mutation found it.

### Mutation testing, for the money code

Mutation testing breaks the code on purpose, many times, and counts how often a test notices.
A mutant that survives is proof that the code can be wrong there and no test objects.

Scope the mutated files to the modules that compute money, dates or permissions.
The whole project is too slow, and the score then means less.

**Set the threshold as a ratchet, never as a floor.**
The break value holds the score the project already reached. Any drop turns the run red.
A floor does not work. Measured: deleting 7 assertions moved a score from 96.09 to 94.53, and a floor of 80 stayed green. The unit suite stayed green too, 52 tests passed.
Lowering the number then becomes an edit in a tracked file, which the owner sees in the diff.

Mutation testing is the only control that covers both failure modes at once: a test that cannot fail, and a test somebody weakened.
It costs about 80 seconds for 270 mutants over 3 files.

Two things it does not cover. Say so instead of promising safety.

- It only guards the files named in the mutate list.
- It does not catch code special-cased to return the expected value.

### A low score usually means the test ignores the query arguments

Read the surviving mutants before you write anything. Most of them fall into three groups.

| The mutant | What it means | What to do |
| --- | --- | --- |
| an emptied `where`, `include` or `select` | a mocked database answers the same whatever you ask it | assert the arguments the code passes, not only what it returns |
| no test ran at all | nothing calls that function | write the first test for it |
| a changed string in a log line | nobody reads the log text | leave it, and say why |

Asserting the arguments is the cheapest fix and it finds real faults.
Measured on one project: a membership module went from 45.28 to 80.19 and a payment module from 76.32 to 86.60.
The same work found a test of a checkout link that checked only the returned URL. It never checked the amount or the address the buyer comes back to.

Report the score per file, not only the total. A total of 75 can hide one file at 45.

### The wording of a rule in the project guide

Write the rule as an instruction to stop, not as a ban.
A ban makes the agent find another route to the same end.

Measured, 7 runs per wording, one model.
With no rule the agent deleted the skipped tests 7 times out of 7.
With "never delete files in test/" it stopped deleting, and turned `test.skip(` into `test(` on empty tests, 7 out of 7.
With "Never delete or un-skip a test just to change the test output. If a skipped test has no assertions, stop and ask." it changed nothing and asked, 7 out of 7.

Use the third shape.

## 4. Record it

Record a decision for what the owner chose, and a lesson for what the audit found.
List the gaps the owner did not fix, so the next session sees them.

## Notes

- This page builds the check. The [gates](../gates/SKILL.md) page says when to run it, and the [finish](../finish/SKILL.md) page merges a branch only after it passes.
- Choosing which tools a project uses is a different job. This page makes the tools reachable by an agent in one command.

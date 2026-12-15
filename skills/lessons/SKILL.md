---
name: lessons
description: Look up the rules this project has already learned, with agent-steddy lessons find. Use it before a change that is not trivial, after a command or an approach failed, and when the owner corrects you. A rule that fits can save a repeat of a mistake that the project recorded before.
---

# Lessons

This project keeps the rules its agents learned in a lessons file.
Each rule has a key and a When line, the situation it applies to.
No prompt carries them, so you ask for them.

## Look up

Run `agent-steddy lessons find "<the goal and the plan>"` at these moments:

- before a change that is not trivial: put the goal and the plan in the query;
- after a command or an approach failed: put the command and the error in the query;
- when the owner corrects you: put the correction in the query.

Use the words of the situation: the command, the file, the step.
The search matches the rule and its When line, so a task name alone finds little.

## Read a hit

A hit is one rule, with its key, its count and its When line.
It also says where the rule was promoted: a role card, the walls file or a guard.
Read the whole entry in the lessons file before you lean on a rule.
Follow first the rules that repeated and the rules from the owner.
A guard rule is a hook: the command it names is denied.
No hit means that no recorded rule fits, not that no risk exists.

## Record

When the task ends, the [finish skill](../finish/SKILL.md) says how to record a lesson with `agent-steddy record lesson`.
A rule that repeats keeps its key, so the kit counts it.

import contextlib
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import guard_bash  # noqa: E402
import guard_cases  # noqa: E402
import lessons  # noqa: E402
import project_config  # noqa: E402
from local_state import Refuse  # noqa: E402

CONFIG = project_config.DEFAULTS


@contextlib.contextmanager
def project():
    with tempfile.TemporaryDirectory() as tmp:
        yield pathlib.Path(tmp).resolve()


def lessons_text(*entries):
    """A lessons file: the template's format block, then one entry per (date, task, roles, rule line), newest first."""
    out = ["# Lessons", "", "```text", "## <date> - <task> - roles: <a, b>", "- Rule [<key>]: <rule>", "```", ""]
    for date, task, roles, rule in entries:
        out += [f"## {date} - {task} - roles: {roles}", "- Worked: w", "- Exposed: e", rule, ""]
    return "\n".join(out)


def put(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(root):
    return {str(path.relative_to(root)): path.read_text() for path in sorted(root.rglob("*")) if path.is_file()}


def sections(lines):
    """title -> the lines below it, from the report's blank-line separated sections."""
    found, current = {}, None
    for line in lines:
        if not line:
            current = None
        elif current is None:
            current = found.setdefault(line.split(":")[0], [])
        else:
            current.append(line)
    return found


CARD = """# Role: Web

Mission: build pages.

## Standards

- Stay in web/.

## Pitfalls

- An old lesson (lessons: 2026-01-01, 2026-01-02)
  with a second line
- Check the output twice

## Tools

- rg
"""

TWICE = (
    ("2026-10-30", "task b", "web, docs", "- Rule [commit-by-path]: commit each file by path"),
    ("2026-10-28", "task a", "web", "- Rule [commit-by-path]: commit by path, never git add all"),
)


class Parse(unittest.TestCase):
    def test_entries_and_their_fields(self):
        text = lessons_text(
            ("2026-10-30", "a task - with a dash", "web, docs", "- Rule [commit-by-path]: commit by path"),
            ("2026-10-29", "old", "web", "- Rule: an old rule without a key"),
            ("2026-10-28", "done", "web", "- Rule [clear-cache]: clear it [promoted -> docs/agents/roles/web.md]"),
            ("2026-10-27", "nothing", "web", "- Rule: none"),
        )
        got = [(e.date, e.task, e.roles, e.key, e.rule, e.promoted) for e in lessons.parse(text)]
        self.assertEqual(got, [
            ("2026-10-30", "a task - with a dash", ["web", "docs"], "commit-by-path", "commit by path", None),
            ("2026-10-29", "old", ["web"], None, "an old rule without a key", None),
            ("2026-10-28", "done", ["web"], "clear-cache", "clear it", "docs/agents/roles/web.md"),
            ("2026-10-27", "nothing", ["web"], None, "none", None),
        ])

    def test_what_is_not_an_entry_is_skipped(self):
        cases = {
            "a heading inside a fence": "# L\n\n```\n## 2026-01-01 - x - roles: a\n- Rule [k]: r\n```\n",
            "an entry with no rule line": "## 2026-01-01 - x - roles: a\n- Worked: w\n- Exposed: e\n",
            "a rule line below a heading that is not an entry": "## Notes\n- Rule [k]: r\n",
            "a rule line that is not an exact Rule line": "## 2026-01-01 - x - roles: a\n- Rule [Bad_Key]: r\n- Rules: r\n",
            "an empty file": "",
        }
        for name, text in cases.items():
            self.assertEqual(lessons.parse(text), [], name)

    def test_a_heading_without_roles_and_a_rule_after_other_lines_still_parse(self):
        entries = lessons.parse("## 2026-01-01 - plain task\n- Worked: w\n- Exposed: e\n- Rule [k]: r\n\n## Notes\n- Rule [other]: not an entry\n")
        self.assertEqual([(e.task, e.roles, e.key) for e in entries], [("plain task", [], "k")])

    def test_the_line_index_points_at_the_rule_line(self):
        text = lessons_text(*TWICE)
        lines = text.split("\n")
        for entry in lessons.parse(text):
            self.assertTrue(lines[entry.line].startswith("- Rule [commit-by-path]"), entry)

    def test_a_missing_or_unreadable_file_reads_as_no_entries(self):
        with project() as root:
            self.assertEqual(lessons.read(root / "nope.md"), [])
            (root / "bad.md").write_bytes(b"\xff\xfe## x")
            self.assertEqual(lessons.read(root / "bad.md"), [])
            self.assertEqual(lessons.read(root), [])  # a folder


class Due(unittest.TestCase):
    def entries(self, *rows):
        return lessons.parse(lessons_text(*rows))

    def test_a_key_seen_twice_is_due_and_the_most_seen_come_first_then_by_key(self):
        rows = [("2026-10-%02d" % day, f"t{day}", "web", f"- Rule [{key}]: r") for day, key in enumerate(["b", "a", "c", "c", "b", "c", "once"], start=1)]
        self.assertEqual([(key, len(group)) for key, group in lessons.due(self.entries(*rows))], [("c", 3), ("b", 2)])

    def test_a_promoted_key_and_unkeyed_lines_are_not_due(self):
        marked = " [promoted -> docs/agents/roles/web.md]"
        entries = self.entries(("2026-10-03", "c", "web", "- Rule [k]: r"), ("2026-10-02", "b", "web", "- Rule [k]: r" + marked), ("2026-10-01", "a", "web", "- Rule [k]: r"),
                               ("2026-10-03", "d", "web", "- Rule: same"), ("2026-10-02", "e", "web", "- Rule: same"), ("2026-10-02", "f", "web", "- Rule: none"), ("2026-10-01", "g", "web", "- Rule: none"))
        self.assertEqual(lessons.due(entries), [])

    def test_a_group_is_newest_first_by_date_then_by_place_in_the_file(self):
        rows = [("2026-10-02", "first in file", "web", "- Rule [k]: one"), ("2026-10-02", "second in file", "web", "- Rule [k]: two"), ("2026-10-03", "newest", "web", "- Rule [k]: three"), ("2026-10-01", "oldest", "web", "- Rule [k]: four")]
        group = lessons.groups(self.entries(*rows))["k"]
        self.assertEqual([entry.task for entry in group], ["newest", "first in file", "second in file", "oldest"])

    def test_the_nudge_line_names_at_most_three_keys(self):
        cases = {
            1: "Learning loop: 1 rule(s) seen twice and not promoted (k1); run agent-steddy lessons check.",
            3: "Learning loop: 3 rule(s) seen twice and not promoted (k1, k2, k3); run agent-steddy lessons check.",
            4: "Learning loop: 4 rule(s) seen twice and not promoted (k1, k2, k3, ...); run agent-steddy lessons check.",
        }
        for count, line in cases.items():
            with project() as root:
                rows = [(f"2026-10-0{n}", f"t{k}{n}", "web", f"- Rule [k{k}]: r") for k in range(1, count + 1) for n in (1, 2)]
                path = put(root, "l.md", lessons_text(*rows))
                self.assertEqual(lessons.nudge(path), line, count)

    def test_the_nudge_is_empty_when_nothing_is_due_or_the_file_is_missing(self):
        with project() as root:
            self.assertEqual(lessons.nudge(root / "none.md"), "")
            self.assertEqual(lessons.nudge(put(root, "l.md", lessons_text(TWICE[0]))), "")

    def test_the_repeat_notice_counts_the_key_and_suggests_the_roles_most_common_first(self):
        with project() as root:
            rows = [("2026-10-03", "c", "docs", "- Rule [k]: r"), ("2026-10-02", "b", "web, docs", "- Rule [k]: r"), ("2026-10-01", "a", "docs, web, ops", "- Rule [k]: r"), ("2026-10-01", "z", "web", "- Rule [other]: r")]
            path = put(root, "l.md", lessons_text(*rows))
            self.assertEqual(lessons.repeat_notice(path, "k"), [
                "k is now seen 3 times",
                "agent-steddy lessons promote k --to docs",
                "roles in these entries, most common first: docs (3), web (2), ops (1)",
                "a rule about safety, data or money goes --to walls instead",
            ])
            self.assertEqual(lessons.repeat_notice(path, "other"), [])  # seen once
            self.assertEqual(lessons.repeat_notice(path, "unknown"), [])

    def test_the_repeat_notice_stays_quiet_for_a_promoted_key_with_no_line_after_the_promotion_and_a_key_with_no_roles(self):
        with project() as root:
            marked = " [promoted -> docs/agents/roles/web.md]"
            path = put(root, "l.md", lessons_text(("2026-10-02", "b", "web", "- Rule [k]: r" + marked), ("2026-10-01", "a", "web", "- Rule [k]: r" + marked)))
            self.assertEqual(lessons.repeat_notice(path, "k"), [])
            path = put(root, "l2.md", "## 2026-10-02 - b\n- Rule [k]: r\n\n## 2026-10-01 - a\n- Rule [k]: r\n")
            self.assertEqual(lessons.repeat_notice(path, "k")[:2], ["k is now seen 2 times", "agent-steddy lessons promote k --to <role>"])


class Slugs(unittest.TestCase):
    def test_a_suggested_key_is_a_short_valid_slug(self):
        cases = {
            "Commit by path, never git add all": "commit-by-path-never",
            "The cache must be cleared": "cache-must-cleared",
            "x" * 60: "x" * 40,
            "internationalization localization documentation synchronization": "internationalization-localization",
            "!!!": "rule",
            "": "rule",
        }
        for text, key in cases.items():
            self.assertEqual(lessons.suggest_key(text), key, text)
            lessons.valid_key(lessons.suggest_key(text))

    def test_similarity_is_symmetric_from_zero_to_one(self):
        self.assertEqual(lessons.similarity("a b c", "a b c"), 1.0)
        self.assertEqual(lessons.similarity("", "a"), 0.0)
        self.assertEqual(lessons.similarity("a", "..."), 0.0)
        pairs = [("Run the tests before commit", "Run the tests before you commit"), ("commit by path", "clear the cache")]
        for a, b in pairs:
            self.assertEqual(lessons.similarity(a, b), lessons.similarity(b, a))
        near, far = (lessons.similarity(*pair) for pair in pairs)
        self.assertGreater(near, lessons.ALIKE)
        self.assertLess(far, lessons.ALIKE)


class Nearest(unittest.TestCase):
    """The ranking behind the refusal of a new key that looks like a recorded rule; every score below was computed by the code."""

    def entries(self):
        return lessons.parse(lessons_text(
            ("2026-01-03", "c", "web", "- Rule [pin-toolchain]: pin the toolchain version in CI\n  - When: a build differs between two machines"),
            ("2026-01-02", "b", "web", "- Rule [pin-toolchain]: pin the toolchain in CI so every machine builds the same result\n  - When: a build passes on one machine and fails on another"),
            ("2026-01-02", "b2", "web", "- Rule [zz-pin-compiler]: pin the compiler version in CI\n  - When: a build differs between two machines\n- Rule [aa-pin-compiler]: pin the compiler version in CI\n  - When: a build differs between two machines"),
            ("2026-01-01", "a", "web", "- Rule [old-pin]: pin the compiler version in CI [retired -> pin-toolchain]\n  - When: a build differs between two machines"),
            ("2026-01-01", "a0", "web", "- Rule [no-when]: pin the compiler version in CI"),
            ("2026-01-01", "a1", "web", "- Rule [unrelated]: commit by path\n  - When: about to run git add"),
        ))

    RULE, WHEN = "pin the compiler version in CI", "a build differs between two machines"

    def test_a_key_scores_as_its_best_entry_from_the_rule_text_and_the_when_line(self):
        got = [(score, key) for score, key, _ in lessons.nearest(self.entries(), self.RULE, self.WHEN, limit=10)]
        self.assertEqual(got, [(1.0, "aa-pin-compiler"), (1.0, "zz-pin-compiler"), (0.889, "pin-toolchain"), (0.667, "no-when"), (0.0, "unrelated")])  # ties by key; a rule with no When counts by its text
        rule_only = [(score, key) for score, key, _ in lessons.nearest(self.entries(), self.RULE, None, limit=10)]
        self.assertEqual(rule_only, [(1.0, "no-when"), (0.667, "aa-pin-compiler"), (0.667, "zz-pin-compiler"), (0.5, "pin-toolchain"), (0.0, "unrelated")])

    def test_a_retired_key_is_left_out_and_three_keys_come_back_by_default(self):
        entries = self.entries()
        self.assertNotIn("old-pin", [key for _, key, _ in lessons.nearest(entries, self.RULE, self.WHEN, limit=10)])
        self.assertEqual([key for _, key, _ in lessons.nearest(entries, self.RULE, self.WHEN)], ["aa-pin-compiler", "zz-pin-compiler", "pin-toolchain"])
        self.assertEqual([len(group) for _, _, group in lessons.nearest(entries, self.RULE, self.WHEN)], [1, 1, 2])  # the entries of the key come with its score

    def test_nothing_recorded_or_nothing_to_compare_scores_nothing(self):
        self.assertEqual(lessons.nearest([], self.RULE, self.WHEN), [])
        self.assertEqual(lessons.nearest(self.entries(), "the of and", None, limit=1)[0][:2], (0.0, "aa-pin-compiler"))  # only function words: no term, no score

    def test_the_same_terms_in_another_order_or_form_score_one(self):
        self.assertEqual(lessons.nearest(self.entries(), "pin the toolchain version in CI", "two machines: a build differs between them", limit=1)[0][:2], (1.0, "pin-toolchain"))

    def test_the_line_sits_below_a_paraphrase_of_one_rule_and_above_a_shared_frame(self):
        entries = lessons.parse(lessons_text(("2026-01-01", "a", "web", "- Rule [commit-by-path]: commit by path, never stage everything\n  - When: about to run git add before a commit")))
        paraphrase = lessons.nearest(entries, "never stage everything, commit by path", "about to run git add before a commit")[0][0]
        frame = lessons.nearest(entries, "run the new script on a copy of the data before the real run", "about to run an import script")[0][0]
        self.assertEqual((paraphrase, frame), (1.0, 0.316))
        self.assertTrue(frame < lessons.NEAR <= paraphrase)


class Check(unittest.TestCase):
    def run_check(self, root):
        return lessons.check(root, CONFIG)

    def test_a_project_with_no_records_says_none_in_every_section(self):
        with project() as root:
            found = sections(self.run_check(root))
            self.assertEqual(list(found), ["Due", "Broken after promotion", "No When", "Unkeyed", "Cards to prune"])
            self.assertEqual(list(found.values()), [["  none"]] * 5)

    def test_due_lists_the_dates_the_tasks_the_roles_and_the_command(self):
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(*TWICE, ("2026-10-27", "other", "web", "- Rule [once]: r")))
            due = sections(self.run_check(root))["Due"]
            self.assertEqual(due, [
                "  commit-by-path: seen 2 times (2026-10-28, 2026-10-30)",
                "    tasks: task b; task a",
                "    agent-steddy lessons promote commit-by-path --to web",
                "    roles in these entries, most common first: web (2), docs (1)",
                "    a rule about safety, data or money goes --to walls instead",
            ])

    def test_unkeyed_lines_get_a_suggested_key_and_the_ones_that_look_alike_are_paired(self):
        rows = [
            ("2026-10-05", "five", "web", "- Rule: Run the tests before you commit"),
            ("2026-10-04", "four", "web", "- Rule: none"),
            ("2026-10-03", "three", "web", "- Rule: Run the tests before commit"),
            ("2026-10-02", "two", "web", "- Rule [kept]: has a key"),
            ("2026-10-01", "one", "web", "- Rule: Clear the CI cache"),
        ]
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(*rows))
            unkeyed = sections(self.run_check(root))["Unkeyed"]
            self.assertEqual(unkeyed[0], "  2026-10-05 - five: Run the tests before you commit")
            self.assertEqual(unkeyed[1], "    suggested key: run-tests-before-commit")
            self.assertEqual(sum(line.startswith("    suggested key:") for line in unkeyed), 3)  # none and keyed lines are left out
            alike = [line for line in unkeyed if "looks alike" in line]
            self.assertEqual(len(alike), 1, unkeyed)
            self.assertIn("2026-10-05 - five and 2026-10-03 - three; give both the same key", alike[0])

    def test_a_hand_promoted_unkeyed_line_is_not_listed(self):
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(("2026-10-01", "one", "web", "- Rule: old rule [promoted -> docs/agents/roles/web.md]")))
            self.assertEqual(sections(self.run_check(root))["Unkeyed"], ["  none"])

    def test_a_card_with_more_than_twelve_pitfalls_is_listed_and_one_with_twelve_is_not(self):
        words = "apple river stone cloud forest garden window button hammer ladder pencil rocket silver tunnel violet wagon yellow zebra anchor basket candle dragon engine falcon glacier harbor island jungle kettle lantern marble needle orchard pepper quartz saddle temple umbrella valley whistle".split()

        def card(count):
            bullets = "".join(f"- {words[3 * n]} {words[3 * n + 1]} {words[3 * n + 2]}\n" for n in range(count))
            return CARD.split("## Pitfalls")[0] + "## Pitfalls\n\n" + bullets + "\n## Tools\n\n- rg\n"
        with project() as root:
            put(root, "docs/agents/roles/big.md", card(13))
            put(root, "docs/agents/roles/ok.md", card(12))
            prune = sections(self.run_check(root))["Cards to prune"]
            self.assertEqual(prune, ["  big: 13 pitfalls, more than 12; merge duplicates and drop stale ones"])

    def test_pitfalls_that_look_alike_in_one_card_are_paired_and_placeholders_and_nested_lines_are_not_counted(self):
        text = CARD.replace("- Check the output twice\n", "- Check the output twice\n- Never run git stash on a tree that agents share (lessons: 2026-10-01, 2026-10-02)\n- Do not run git stash on a tree that agents share\n- None recorded yet; the second time a mistake happens, add it here as a rule.\n- <a lesson seen twice: what happened, and the rule it gives>.\n  - a nested bullet that is no pitfall\n")
        self.assertEqual(len(lessons.pitfall_texts(text)), 4)
        with project() as root:
            put(root, "docs/agents/roles/web.md", text)
            put(root, "docs/agents/roles/docs.md", CARD)
            prune = sections(self.run_check(root))["Cards to prune"]
            self.assertEqual(len(prune), 1, prune)
            self.assertTrue(prune[0].startswith('  web: "Never run git stash on a tree that agents share" looks like "Do not run git stash on a tree that agents share" ('), prune[0])

    def test_a_card_with_no_pitfalls_section_and_a_missing_roles_folder_are_fine(self):
        with project() as root:
            put(root, "docs/agents/roles/bare.md", "# Role: Bare\n\nMission: x.\n")
            self.assertEqual(sections(self.run_check(root))["Cards to prune"], ["  none"])
        with project() as root:
            put(root, "docs/agents/roles", "a file where the folder should be")
            self.assertEqual(sections(self.run_check(root))["Cards to prune"], ["  none"])

    def test_the_paths_come_from_the_config(self):
        config = {**CONFIG, "records": {**CONFIG["records"], "lessons": "notes/l.md", "roles": "notes/cards"}}
        with project() as root:
            put(root, "notes/l.md", lessons_text(*TWICE))
            put(root, "notes/cards/web.md", CARD)
            self.assertEqual(len(sections(lessons.check(root, config))["Due"]), 5)

    def test_more_than_ten_pairs_are_cut_with_a_count(self):
        rows = [("2026-10-%02d" % n, f"t{n}", "web", "- Rule: run the tests before you commit") for n in range(1, 8)]  # 21 pairs
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(*rows))
            unkeyed = sections(self.run_check(root))["Unkeyed"]
            self.assertEqual(sum("looks alike" in line for line in unkeyed), 10)
            self.assertEqual(unkeyed[-1], "  ... and 11 more pairs")


class Promote(unittest.TestCase):
    def setup(self, root, card=CARD, rows=TWICE):
        put(root, "docs/agents/lessons.md", lessons_text(*rows))
        if card is not None:
            put(root, "docs/agents/roles/web.md", card)

    def test_a_rule_goes_to_the_end_of_the_pitfalls_and_every_rule_line_with_the_key_is_marked(self):
        with project() as root:
            self.setup(root)
            put(root, "docs/agents/lessons.md", lessons_text(*TWICE, ("2026-10-27", "other", "web", "- Rule [other-key]: not this one")))
            said = lessons.promote(root, CONFIG, "commit-by-path", "web")
            self.assertEqual(said, [
                "added to docs/agents/roles/web.md: - commit each file by path (lessons: 2026-10-28, 2026-10-30)",
                "marked 2 Rule lines of commit-by-path in docs/agents/lessons.md as [promoted -> docs/agents/roles/web.md]",
            ])
            self.assertEqual((root / "docs/agents/roles/web.md").read_text(), CARD.replace("- Check the output twice\n", "- Check the output twice\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n"))
            marked = (root / "docs/agents/lessons.md").read_text()
            self.assertIn("- Rule [commit-by-path]: commit each file by path [promoted -> docs/agents/roles/web.md]\n", marked)
            self.assertIn("- Rule [commit-by-path]: commit by path, never git add all [promoted -> docs/agents/roles/web.md]\n", marked)
            self.assertIn("- Rule [other-key]: not this one\n", marked)
            self.assertEqual(marked.count("[promoted ->"), 2)
            self.assertEqual(lessons.due(lessons.parse(marked)), [])

    def test_the_newest_rule_text_is_the_default_and_text_replaces_it(self):
        with project() as root:
            self.setup(root)
            lessons.promote(root, CONFIG, "commit-by-path", "web", text="  Commit by path only.  ")
            self.assertIn("- Commit by path only. (lessons: 2026-10-28, 2026-10-30)\n", (root / "docs/agents/roles/web.md").read_text())

    def test_a_placeholder_bullet_is_replaced_and_the_rest_of_the_card_is_kept(self):
        for placeholder in ["- None recorded yet; the second time a mistake happens, add it here as a rule.", "- <a lesson seen twice: what happened, and the rule it gives>."]:
            with project() as root:
                card = CARD.split("## Pitfalls")[0] + f"## Pitfalls\n\n{placeholder}\n\n## Tools\n\n- rg\n"
                self.setup(root, card)
                lessons.promote(root, CONFIG, "commit-by-path", "web")
                self.assertEqual((root / "docs/agents/roles/web.md").read_text(), card.replace(placeholder, "- commit each file by path (lessons: 2026-10-28, 2026-10-30)"))

    def test_the_pitfalls_section_is_found_at_the_end_of_a_card_with_or_without_a_final_newline(self):
        for tail in ["", "\n"]:
            with project() as root:
                self.setup(root, "# Role: Web\n\n## Pitfalls\n\n- one" + tail)
                lessons.promote(root, CONFIG, "commit-by-path", "web")
                self.assertEqual((root / "docs/agents/roles/web.md").read_text(), "# Role: Web\n\n## Pitfalls\n\n- one\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n", repr(tail))

    def test_an_empty_pitfalls_section_gets_its_first_bullet_below_a_blank_line(self):
        for card in ["# R\n\n## Pitfalls\n", "# R\n\n## Pitfalls\n\n## Tools\n\n- rg\n"]:
            with project() as root:
                self.setup(root, card)
                lessons.promote(root, CONFIG, "commit-by-path", "web")
                text = (root / "docs/agents/roles/web.md").read_text()
                self.assertIn("## Pitfalls\n\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n", text)
                self.assertTrue(text.endswith("- rg\n") or text.endswith("2026-10-30)\n"))
                self.assertEqual(text.count("## Pitfalls"), 1)

    def test_a_card_with_no_pitfalls_section_gets_one_at_the_end(self):
        for card in ["# Role: Web\n\n## Tools\n\n- rg\n", "# Role: Web\n\n## Tools\n\n- rg", "# Role: Web\n\n## Tools\n\n- rg\n\n\n"]:
            with project() as root:
                self.setup(root, card)
                lessons.promote(root, CONFIG, "commit-by-path", "web")
                self.assertEqual((root / "docs/agents/roles/web.md").read_text(), "# Role: Web\n\n## Tools\n\n- rg\n\n## Pitfalls\n\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n", repr(card))

    def test_a_pitfalls_heading_inside_a_code_fence_is_not_the_section(self):
        with project() as root:
            self.setup(root, "# R\n\n```\n## Pitfalls\n```\n")
            lessons.promote(root, CONFIG, "commit-by-path", "web")
            self.assertTrue((root / "docs/agents/roles/web.md").read_text().endswith("```\n\n## Pitfalls\n\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n"))

    def test_walls_creates_the_file_with_a_header_and_the_next_rule_goes_below(self):
        with project() as root:
            self.setup(root, card=None, rows=[*TWICE, ("2026-10-27", "x", "web", "- Rule [k2]: r2"), ("2026-10-26", "y", "web", "- Rule [k2]: r2")])
            said = lessons.promote(root, CONFIG, "commit-by-path", "walls")
            self.assertEqual(said[0], "added to docs/agents/walls.md: - commit each file by path (lessons: 2026-10-28, 2026-10-30)")
            walls = (root / "docs/agents/walls.md").read_text()
            self.assertTrue(walls.startswith("# Walls\n\n"), walls)
            self.assertIn("Every role reads this file at gate 2", walls)
            self.assertTrue(walls.endswith("\n\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n"), repr(walls))
            self.assertIn("[promoted -> docs/agents/walls.md]", (root / "docs/agents/lessons.md").read_text())
            lessons.promote(root, CONFIG, "k2", "walls")
            self.assertEqual((root / "docs/agents/walls.md").read_text().count("# Walls"), 1)
            self.assertEqual((root / "docs/agents/walls.md").read_text().splitlines()[-2:], ["- commit each file by path (lessons: 2026-10-28, 2026-10-30)", "- r2 (lessons: 2026-10-26, 2026-10-27)"])

    def test_an_existing_walls_file_is_kept_whether_or_not_it_ends_with_a_newline(self):
        for original in ["# My walls\n\n- one\n", "# My walls\n\n- one"]:
            with project() as root:
                self.setup(root, card=None)
                put(root, "docs/agents/walls.md", original)
                lessons.promote(root, CONFIG, "commit-by-path", "walls")
                self.assertEqual((root / "docs/agents/walls.md").read_text(), "# My walls\n\n- one\n- commit each file by path (lessons: 2026-10-28, 2026-10-30)\n", original)

    def test_the_config_names_the_cards_the_walls_and_the_lessons(self):
        config = {**CONFIG, "records": {**CONFIG["records"], "lessons": "notes/l.md", "roles": "notes/cards", "walls": "notes/w.md"}}
        with project() as root:
            put(root, "notes/l.md", lessons_text(*TWICE))
            put(root, "notes/cards/web.md", CARD)
            lessons.promote(root, config, "commit-by-path", "web")
            self.assertIn("[promoted -> notes/cards/web.md]", (root / "notes/l.md").read_text())
            self.assertIn("- commit each file by path", (root / "notes/cards/web.md").read_text())
        with project() as root:
            put(root, "notes/l.md", lessons_text(*TWICE))
            lessons.promote(root, config, "commit-by-path", "walls")
            self.assertTrue((root / "notes/w.md").is_file())
            self.assertIn("[promoted -> notes/w.md]", (root / "notes/l.md").read_text())

    def test_a_key_seen_once_needs_force(self):
        with project() as root:
            self.setup(root, rows=[TWICE[0]])
            before = snapshot(root)
            with self.assertRaises(Refuse) as caught:
                lessons.promote(root, CONFIG, "commit-by-path", "web")
            self.assertEqual(caught.exception.code, 2)
            self.assertIn("seen 1 time, fewer than 2", str(caught.exception))
            self.assertIn("--force", str(caught.exception))
            self.assertEqual(snapshot(root), before)
            said = lessons.promote(root, CONFIG, "commit-by-path", "web", force=True)
            self.assertIn("(lessons: 2026-10-30)", said[0])
            self.assertIn("marked 1 Rule line of commit-by-path", said[1])

    def test_every_refusal_exits_2_and_changes_nothing(self):
        marked = " [promoted -> docs/agents/roles/docs.md]"
        cases = [
            ("an unknown key", TWICE, "nope", "web", None, "no rule has the key 'nope'"),
            ("a key with no entry that carries it", [("2026-10-01", "a", "web", "- Rule: unkeyed")], "unkeyed", "web", None, "no rule has the key"),
            ("a promoted key", [("2026-10-02", "b", "web", "- Rule [k]: r"), ("2026-10-01", "a", "web", "- Rule [k]: r" + marked)], "k", "web", None, "already promoted: docs/agents/roles/docs.md"),
            ("a role with no card", TWICE, "commit-by-path", "ops", None, "docs/agents/roles/ops.md does not exist; copy templates/roles/role-card.md from the plugin"),
            ("a role that is not a name", TWICE, "commit-by-path", "../web", None, "bad target"),
            ("a role that is empty", TWICE, "commit-by-path", "", None, "bad target"),
            ("an empty text", TWICE, "commit-by-path", "web", "  ", "single line that is not empty"),
            ("a two line text", TWICE, "commit-by-path", "web", "a\nb", "single line that is not empty"),
            ("a text with the marker", TWICE, "commit-by-path", "web", "x [promoted -> y]", "must not contain"),
        ]
        for name, rows, key, to, text, reason in cases:
            with project() as root:
                self.setup(root, rows=rows)
                before = snapshot(root)
                with self.assertRaises(Refuse, msg=name) as caught:
                    lessons.promote(root, CONFIG, key, to, text=text)
                self.assertEqual(caught.exception.code, 2, name)
                self.assertIn(reason, str(caught.exception), name)
                self.assertEqual(snapshot(root), before, name)

    def test_force_does_not_lift_the_other_refusals(self):
        with project() as root:
            self.setup(root)
            for key, to in [("nope", "web"), ("commit-by-path", "ops")]:
                with self.assertRaises(Refuse):
                    lessons.promote(root, CONFIG, key, to, force=True)

    def test_walls_needs_no_card_and_a_missing_lessons_file_is_an_unknown_key(self):
        with project() as root:
            with self.assertRaises(Refuse) as caught:
                lessons.promote(root, CONFIG, "k", "walls")
            self.assertIn("no rule has the key", str(caught.exception))
            self.assertFalse((root / "docs").exists())

    def test_after_a_promotion_nothing_is_due_and_a_second_promotion_is_refused(self):
        with project() as root:
            self.setup(root)
            lessons.promote(root, CONFIG, "commit-by-path", "web")
            path = root / "docs/agents/lessons.md"
            self.assertEqual(lessons.nudge(path), "")
            self.assertEqual(lessons.repeat_notice(path, "commit-by-path"), [])
            self.assertEqual(sections(lessons.check(root, CONFIG))["Due"], ["  none"])
            with self.assertRaises(Refuse):
                lessons.promote(root, CONFIG, "commit-by-path", "walls")


PATTERN = "acme-cli config push"
CONFIG_FILE = ".claude/agent-steddy.json"
CASES_FILE = "docs/agents/guard-cases.txt"
GUARD_MARK = f" [promoted -> guard: {PATTERN}]"
RULE_NEWEST = "commit each file by path"  # the rule text of the newest entry of TWICE


class PromoteToGuard(unittest.TestCase):
    def setup(self, root, rows=TWICE, config_text=None, cases=None):
        put(root, "docs/agents/lessons.md", lessons_text(*rows))
        put(root, "docs/agents/roles/web.md", CARD)
        if config_text is not None:
            put(root, CONFIG_FILE, config_text)
        if cases is not None:
            put(root, CASES_FILE, cases)

    def promote(self, root, config=CONFIG, pattern=PATTERN, **extra):
        return lessons.promote(root, config, "commit-by-path", "guard", pattern=pattern, **extra)

    def refused(self, root, reason, **extra):
        before = snapshot(root)
        with self.assertRaises(Refuse) as caught:
            self.promote(root, **extra)
        self.assertEqual(caught.exception.code, 2)
        self.assertIn(reason, str(caught.exception))
        self.assertEqual(snapshot(root), before)

    def test_a_guard_writes_the_deny_rule_the_case_and_the_marker_and_the_guard_then_holds(self):
        with project() as root:
            self.setup(root)
            said = self.promote(root)
            self.assertEqual(said, [
                f'added to {CONFIG_FILE}: commands.deny {{"match": "{PATTERN}", "reason": "Recorded rule commit-by-path: {RULE_NEWEST}"}}',
                f"added to {CASES_FILE}: deny {PATTERN}",
                f"marked 2 Rule lines of commit-by-path in docs/agents/lessons.md as{GUARD_MARK}",
            ])
            written = json.loads((root / CONFIG_FILE).read_text())
            self.assertEqual(written, {"commands": {"deny": [{"match": PATTERN, "reason": f"Recorded rule commit-by-path: {RULE_NEWEST}"}]}})  # a missing file is created with this key only
            self.assertEqual((root / CASES_FILE).read_text(), f"{lessons.CASES_HEADER}\ndeny {PATTERN}\n")
            self.assertEqual(lessons.CASES_HEADER.count("\n"), 0)
            marked = (root / "docs/agents/lessons.md").read_text()
            self.assertEqual(marked.count(GUARD_MARK + "\n"), 2)
            self.assertEqual(snapshot(root)["docs/agents/roles/web.md"], CARD)  # no role card is touched
            self.assertFalse((root / "docs/agents/walls.md").exists())
            config = project_config.load(root)  # what the hook reads
            verdict = guard_bash.judge(f"cd app && {PATTERN} --yes", None, config)
            self.assertEqual(verdict[0], "deny")
            self.assertIn(f"Recorded rule commit-by-path: {RULE_NEWEST}", verdict[1])
            self.assertEqual(guard_cases.run(root, config), (["guard cases: 1 passed, 0 failed"], True))

    def test_the_marker_parses_and_the_rule_reads_as_promoted_to_a_guard(self):
        with project() as root:
            self.setup(root)
            self.promote(root)
            entries = lessons.read(root / "docs/agents/lessons.md")
            self.assertEqual({entry.promoted for entry in entries}, {f"guard: {PATTERN}"})
            self.assertEqual({entry.rule for entry in entries}, {RULE_NEWEST, "commit by path, never git add all"})  # the marker is not part of the rule text
            group = lessons.groups(entries)["commit-by-path"]
            self.assertTrue(lessons.is_guard(group))
            self.assertEqual(lessons.due(entries), [])
            found = lessons.find_lines(entries, "commit each file by path")
            self.assertTrue(found[0].startswith(f"commit-by-path (seen 2 times, promoted -> guard: {PATTERN}): "), found)
            # a role promotion is not a guard
            with project() as other:
                self.setup(other)
                lessons.promote(other, CONFIG, "commit-by-path", "web")
                self.assertFalse(lessons.is_guard(lessons.groups(lessons.read(other / "docs/agents/lessons.md"))["commit-by-path"]))

    def test_text_is_the_reason_the_agent_reads_and_force_lets_a_key_seen_once_through(self):
        with project() as root:
            self.setup(root, rows=[TWICE[0]])
            self.refused(root, "seen 1 time, fewer than 2")
            self.promote(root, text="  Ask the owner: a config push overwrites the live project.  ", force=True)
            deny = json.loads((root / CONFIG_FILE).read_text())["commands"]["deny"]
            self.assertEqual(deny, [{"match": PATTERN, "reason": "Recorded rule commit-by-path: Ask the owner: a config push overwrites the live project."}])

    def test_the_other_keys_of_the_config_and_its_rules_are_kept_and_the_new_rule_comes_last(self):
        original = {"workingBranch": "dev", "verifyCommand": "make verify", "commands": {"alwaysAsk": ["npm publish"], "deny": [{"match": "x y", "reason": "r"}]},
                    "agents": {"allowed": ["acme-*"]}, "extra": {"kept": True}}
        with project() as root:
            self.setup(root, config_text=json.dumps(original))
            self.promote(root)
            written = json.loads((root / CONFIG_FILE).read_text())
            self.assertEqual(list(written), list(original))  # the order of the keys stays
            self.assertEqual({key: value for key, value in written.items() if key != "commands"}, {key: value for key, value in original.items() if key != "commands"})
            self.assertEqual(written["commands"]["alwaysAsk"], ["npm publish"])
            self.assertEqual([rule["match"] for rule in written["commands"]["deny"]], ["x y", PATTERN])
        for commands in ({}, {"alwaysAsk": ["npm publish"]}):  # a commands object with no deny list gets one
            with project() as root:
                self.setup(root, config_text=json.dumps({"commands": commands}))
                self.promote(root)
                self.assertEqual(json.loads((root / CONFIG_FILE).read_text())["commands"], {**commands, "deny": [{"match": PATTERN, "reason": f"Recorded rule commit-by-path: {RULE_NEWEST}"}]})

    def test_the_cases_file_keeps_its_lines_and_a_case_or_a_rule_that_is_there_is_not_added_again(self):
        for before in ["# mine\nallow git status\n", "# mine\nallow git status"]:
            with project() as root:
                self.setup(root, cases=before)
                self.promote(root)
                self.assertEqual((root / CASES_FILE).read_text(), f"# mine\nallow git status\ndeny {PATTERN}\n", repr(before))
        with project() as root:
            self.setup(root, config_text=json.dumps({"commands": {"deny": [{"match": PATTERN}]}}), cases=f"deny {PATTERN}\n")
            said = self.promote(root)
            self.assertEqual(said[:2], [f"{CONFIG_FILE} already denies {PATTERN!r}: commands.deny is as it was", f"{CASES_FILE} already has the case: deny {PATTERN}"])
            self.assertEqual(json.loads((root / CONFIG_FILE).read_text()), {"commands": {"deny": [{"match": PATTERN}]}})
            self.assertEqual((root / CASES_FILE).read_text(), f"deny {PATTERN}\n")
            self.assertIn(GUARD_MARK, (root / "docs/agents/lessons.md").read_text())  # the rule is still marked

    def test_the_config_names_the_cases_file_and_the_lessons_file(self):
        config = {**CONFIG, "records": {**CONFIG["records"], "guardCases": "notes/cases.txt", "lessons": "notes/l.md"}}
        with project() as root:
            put(root, "notes/l.md", lessons_text(*TWICE))
            said = self.promote(root, config)
            self.assertEqual(said[1:], [f"added to notes/cases.txt: deny {PATTERN}", f"marked 2 Rule lines of commit-by-path in notes/l.md as{GUARD_MARK}"])
            self.assertTrue((root / "notes/cases.txt").read_text().endswith(f"deny {PATTERN}\n"))
            self.assertFalse((root / CASES_FILE).exists())

    def test_the_refusals_of_the_other_targets_hold_for_a_guard(self):
        marked = " [promoted -> docs/agents/roles/docs.md]"
        retired = " [retired]"
        for name, rows, key, reason in [
            ("an unknown key", TWICE, "nope", "no rule has the key 'nope'"),
            ("a promoted key", [("2026-10-02", "b", "web", "- Rule [k]: r"), ("2026-10-01", "a", "web", "- Rule [k]: r" + marked)], "k", "already promoted: docs/agents/roles/docs.md"),
            ("a guarded key", [("2026-10-02", "b", "web", "- Rule [k]: r"), ("2026-10-01", "a", "web", "- Rule [k]: r" + GUARD_MARK)], "k", f"already promoted: guard: {PATTERN}"),
            ("a retired key", [("2026-10-02", "b", "web", "- Rule [k]: r" + retired), ("2026-10-01", "a", "web", "- Rule [k]: r" + retired)], "k", "is retired"),
            ("a key seen once", [TWICE[0]], "commit-by-path", "seen 1 time, fewer than 2"),
            ("an empty text", TWICE, "commit-by-path", "single line that is not empty"),
        ]:
            with project() as root:
                self.setup(root, rows=rows)
                before = snapshot(root)
                with self.assertRaises(Refuse, msg=name) as caught:
                    lessons.promote(root, CONFIG, key, "guard", text="  " if "empty text" in name else None, pattern=PATTERN)
                self.assertEqual(caught.exception.code, 2, name)
                self.assertIn(reason, str(caught.exception), name)
                self.assertEqual(snapshot(root), before, name)

    def test_a_pattern_goes_with_a_guard_and_only_with_a_guard(self):
        with project() as root:
            self.setup(root)
            before = snapshot(root)
            for to, pattern, reason in [("guard", None, "--to guard needs --pattern"), ("web", PATTERN, "--pattern goes only with --to guard"), ("walls", PATTERN, "--pattern goes only with --to guard")]:
                with self.assertRaises(Refuse) as caught:
                    lessons.promote(root, CONFIG, "commit-by-path", to, pattern=pattern)
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(reason, str(caught.exception))
            self.assertEqual(snapshot(root), before)

    def test_a_pattern_that_the_guard_does_not_deny_is_refused_and_nothing_is_written(self):
        with project() as root:
            self.setup(root)
            for pattern, reason in [
                ("a | b", "the guard gives allow, not deny, for 'a | b'"),
                ("", "one line that is not empty"), ("  \n ", "one line that is not empty"), ("acme-cli\nconfig push", "one line that is not empty"),
                ("@acme-web acme-cli config push", "cannot start with '@' or '#'"), ("# acme-cli config push", "cannot start with '@' or '#'"),
                ("acme-cli [config] push", "hold ']'"), ("acme-cli [promoted push", "'[promoted'"),
                ("echo 'acme-cli config push'", "not deny"),  # quoted text is never a command
            ]:
                self.refused(root, reason, pattern=pattern)

    def test_a_config_file_that_cannot_be_used_is_refused_and_never_overwritten(self):
        for name, text, reason in [
            ("not json", "{ broken", "cannot use .claude/agent-steddy.json"),
            ("empty", "", "cannot use .claude/agent-steddy.json"),
            ("a list", "[1, 2]", "must be a JSON object"),
            ("commands is a list", '{"commands": []}', "must be a JSON object whose commands.deny"),
            ("commands is null", '{"commands": null}', "must be a JSON object whose commands.deny"),
            ("deny is an object", '{"commands": {"deny": {"match": "x"}}}', "commands.deny, when it has one, is a list"),
        ]:
            with project() as root:
                self.setup(root, config_text=text)
                self.refused(root, reason)
                self.assertEqual((root / CONFIG_FILE).read_text(), text, name)
        with project() as root:
            self.setup(root)
            (root / CONFIG_FILE).mkdir(parents=True)  # a folder where the file should be
            self.refused(root, "cannot use .claude/agent-steddy.json")
        with project() as root:
            self.setup(root, config_text="{}")
            (root / CASES_FILE).mkdir(parents=True)  # the cases file cannot be read: the config stays as it was, too
            self.refused(root, "cannot read the guard cases file docs/agents/guard-cases.txt")
            self.assertEqual((root / CONFIG_FILE).read_text(), "{}")

    def test_a_rule_promoted_to_a_guard_has_its_check_so_it_is_not_broken_when_recorded_again(self):
        again = ("2026-11-02", "task c", "web", "- Rule [commit-by-path]: commit each file by path, again")
        with project() as root:
            self.setup(root)
            self.promote(root)
            path = root / "docs/agents/lessons.md"
            path.write_text(path.read_text() + "\n".join(["## 2026-11-02 - task c - roles: web", "- Worked: w", "- Exposed: e", again[3], ""]))
            entries = lessons.read(path)
            self.assertEqual(len([entry for entry in entries if not entry.promoted]), 1)  # the line recorded after the promotion
            self.assertEqual(lessons.broken(entries), [])
            self.assertEqual(lessons.nudge(path), "")
            self.assertEqual(sections(lessons.check(root, CONFIG))["Broken after promotion"], ["  none"])
            notice = lessons.repeat_notice(path, "commit-by-path")
            self.assertEqual(notice[0], f"commit-by-path is seen again after its promotion to guard: {PATTERN} (3 times in all)")
            self.assertIn("the guard is the check", notice[1])
            self.assertEqual(len(notice), 2)
        with project() as root:  # the same history promoted to a role card is broken: the guard is what changes it
            self.setup(root)
            lessons.promote(root, CONFIG, "commit-by-path", "web")
            path = root / "docs/agents/lessons.md"
            path.write_text(path.read_text() + "\n".join(["## 2026-11-02 - task c - roles: web", "- Worked: w", "- Exposed: e", again[3], ""]))
            self.assertEqual([key for key, _, _ in lessons.broken(lessons.read(path))], ["commit-by-path"])
            self.assertIn("Learning loop: 1 rule(s) broken after promotion (commit-by-path)", lessons.nudge(path))


if __name__ == "__main__":
    unittest.main()


PROMOTED = " [promoted -> docs/agents/walls.md]"


class Items(unittest.TestCase):
    def test_every_rule_line_of_an_entry_is_an_item_with_its_when_its_source_and_its_markers(self):
        text = "\n".join([
            "## 2026-10-30 - two rules - roles: web",
            "- Worked: w",
            "- Rule [a-rule]: do a" + PROMOTED,
            "  - When: about to do a",
            "  - From: owner",
            "- Rule [b-rule]: do b [promoted -> docs/x.md] [retired -> a-rule]",
            "  - From: Review",
            "  - When: about to do b",
            "- Rule [c-rule]: do c [retired]",
            "  - From: someone",
            "",
            "## 2026-10-29 - old - roles: web",
            "- Rule [d-rule]: do d",
            "",
            "  - When: not below a Rule line, so not read",
        ])
        got = [(e.key, e.rule, e.when, e.source, e.promoted, e.retired) for e in lessons.parse(text)]
        self.assertEqual(got, [
            ("a-rule", "do a", "about to do a", "owner", "docs/agents/walls.md", None),
            ("b-rule", "do b", "about to do b", "review", "docs/x.md", "a-rule"),
            ("c-rule", "do c", None, "self", None, ""),
            ("d-rule", "do d", None, "self", None, None),
        ])

    def test_a_retired_key_is_never_due_and_a_promoted_key_recorded_again_is_broken_until_it_has_an_eval_case(self):
        entries = lessons.parse(lessons_text(
            ("2026-10-05", "again", "web", "- Rule [walled]: r"),
            ("2026-10-04", "b", "web", "- Rule [walled]: r" + PROMOTED),
            ("2026-10-03", "a", "web", "- Rule [walled]: r" + PROMOTED),
            ("2026-10-02", "b", "web", "- Rule [gone]: r [retired]"),
            ("2026-10-01", "a", "web", "- Rule [gone]: r [retired]"),
        ))
        self.assertEqual(lessons.due(entries), [])
        self.assertEqual([(key, [e.task for e in after]) for key, _, after in lessons.broken(entries)], [("walled", ["again"])])
        self.assertEqual(lessons.broken(entries, {"walled"}), [])

    def test_the_nudge_names_the_rules_broken_after_promotion_next_to_the_due_ones(self):
        with project() as root:
            path = put(root, "l.md", lessons_text(("2026-10-05", "again", "web", "- Rule [walled]: r"), ("2026-10-04", "b", "web", "- Rule [walled]: r" + PROMOTED),
                                                  ("2026-10-02", "b", "web", "- Rule [twice]: r"), ("2026-10-01", "a", "web", "- Rule [twice]: r")))
            self.assertEqual(lessons.nudge(path), "Learning loop: 1 rule(s) seen twice and not promoted (twice); 1 rule(s) broken after promotion (walled); run agent-steddy lessons check.")
            self.assertEqual(lessons.nudge(path, {"walled"}), "Learning loop: 1 rule(s) seen twice and not promoted (twice); run agent-steddy lessons check.")

    def test_the_repeat_notice_of_a_promoted_rule_recorded_again_asks_for_a_check(self):
        with project() as root:
            path = put(root, "l.md", lessons_text(("2026-10-05", "again", "web", "- Rule [walled]: r"), ("2026-10-04", "b", "web", "- Rule [walled]: r" + PROMOTED)))
            self.assertEqual(lessons.repeat_notice(path, "walled"), [
                "walled is seen again after its promotion to docs/agents/walls.md (2 times in all)",
                "a rule broken after its promotion needs a check that a machine runs, not another note: a commands.deny entry, a handback.required item, a hook or a test",
                "keep it as an eval case with `Key: walled` and a Check command that fails on this case, and run agent-steddy lessons eval",
            ])

    def test_check_lists_the_broken_rules_and_the_rules_with_no_when(self):
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(("2026-10-05", "again", "web", "- Rule [walled]: r"), ("2026-10-04", "b", "web", "- Rule [walled]: r" + PROMOTED),
                                                             ("2026-10-03", "c", "web", "- Rule [gone]: r [retired]")) + "\n## 2026-10-01 - d - roles: web\n- Rule [with-when]: r\n  - When: w\n")
            found = sections(lessons.check(root, CONFIG))
            self.assertEqual(found["Broken after promotion"][:2], ["  walled: promoted -> docs/agents/walls.md, recorded again on 2026-10-05", "    tasks: again"])
            self.assertEqual(found["No When"], ["  walled: add a line '  - When: <the situation, in the words an agent would use then>' under its Rule line of 2026-10-05 - again"])
            self.assertEqual(sections(lessons.check(root, CONFIG, {"walled"}))["Broken after promotion"], ["  none"])


class Find(unittest.TestCase):
    ROWS = (
        ("2026-10-31", "M7 console", "web", "- Rule [test-exit-status]: never pipe a test command into another command; read its exit status before committing" + PROMOTED
         + "\n  - When: about to report that a test, verify or eval run passed, or to commit after one, from a command whose output went through a pipe"),
        ("2026-10-30", "M0", "orchestrator", "- Rule [prove-the-service-runs]: before relying on a CI or hosted service, run one cheap job to prove the account can run it"),
        ("2026-10-29", "setup", "orchestrator", "- Rule [look-at-every-render]: look at every rendered diagram in light and dark before calling it done"),
        ("2026-10-28", "old", "web", "- Rule [old-eval-rule]: report every eval run that passed [retired]"),
    )

    def test_stems_match_word_forms_and_terms_keep_any_script(self):
        self.assertEqual([lessons.stem(w) for w in ["runs", "passed", "running", "status", "process", "focus", "is", "files"]], ["run", "pass", "runn", "status", "process", "focus", "is", "file"])
        self.assertEqual(lessons.terms("Mở đầu video: giải thích khái niệm quá sớm, and the tests"), ["mở", "đầu", "video", "giải", "thích", "khái", "niệm", "quá", "sớm", "test"])

    def test_the_rule_whose_when_fits_the_situation_ranks_first_and_a_retired_rule_is_left_out(self):
        entries = lessons.parse(lessons_text(*self.ROWS))
        ranked = lessons.find(entries, "write a shell script that runs the eval protocol and reports whether each run passed")
        self.assertEqual(ranked[0][2], "test-exit-status")
        self.assertNotIn("old-eval-rule", [item[2] for item in ranked])
        self.assertEqual(lessons.find(entries, "the and of"), [])
        self.assertEqual(lessons.find([], "eval"), [])

    def test_the_lines_name_the_count_the_promotion_the_source_and_the_newest_when(self):
        entries = lessons.parse(lessons_text(*self.ROWS) + "\n## 2026-11-01 - feedback - roles: web\n- Rule [look-at-every-render]: look at every render\n  - When: a diagram is done\n  - From: owner\n")
        self.assertEqual(lessons.find_lines(entries, "render the diagram", 1), [
            "look-at-every-render (seen 2 times, from the owner): look at every render",
            "  when: a diagram is done",
        ])
        self.assertIn("no recorded rule matches", lessons.find_lines(entries, "kubernetes")[0])

    def test_recall_adds_at_most_three_rules_that_share_two_terms_with_the_prompt(self):
        with project() as root:
            path = put(root, "l.md", lessons_text(*self.ROWS))
            lines = lessons.recall(path, "commit after the test run passed")
            self.assertTrue(lines[0].startswith("Lessons that may apply to this prompt (agent-steddy lessons find"), lines)
            self.assertTrue(lines[1].startswith("- test-exit-status (seen 1 time, promoted -> docs/agents/walls.md): never pipe"), lines)
            self.assertEqual(lessons.recall(path, "continue with the dashboards"), [])  # nothing shares two terms
            self.assertEqual(lessons.recall(path, "diagram")[1][:22], "- look-at-every-render")  # a prompt of one term needs one match
            self.assertEqual(lessons.recall(path, ""), [])
            self.assertEqual(lessons.recall(root / "missing.md", "commit after the test run passed"), [])


class Retire(unittest.TestCase):
    def setup(self, root):
        return put(root, "docs/agents/lessons.md", lessons_text(("2026-10-03", "c", "web", "- Rule [new-way]: r"), ("2026-10-02", "b", "web", "- Rule [old-way]: r" + PROMOTED), ("2026-10-01", "a", "web", "- Rule [old-way]: r" + PROMOTED)))

    def test_every_line_of_the_key_is_marked_and_a_promoted_rule_names_its_bullet(self):
        with project() as root:
            path = self.setup(root)
            said = lessons.retire(root, CONFIG, "old-way", "new-way")
            self.assertEqual(said, ["marked 2 Rule lines of old-way in docs/agents/lessons.md as [retired -> new-way]",
                                    "old-way was promoted to docs/agents/walls.md: edit or remove its bullet there by hand"])
            self.assertEqual(path.read_text().count("- Rule [old-way]: r [promoted -> docs/agents/walls.md] [retired -> new-way]\n"), 2)
            self.assertEqual([e.retired for e in lessons.read(path) if e.key == "old-way"], ["new-way", "new-way"])
            self.assertEqual(lessons.retire(root, CONFIG, "new-way"), ["marked 1 Rule line of new-way in docs/agents/lessons.md as [retired]"])

    def test_it_refuses_with_exit_2_and_writes_nothing(self):
        with project() as root:
            path = self.setup(root)
            before = path.read_text()
            for key, by, words in [("nope", None, "no rule has the key 'nope'"), ("old-way", "old-way", "--by must name another recorded rule"),
                                   ("old-way", "nope", "--by must name another recorded rule"), ("old-way", "Bad Key", "bad key")]:
                with self.assertRaises(Refuse, msg=(key, by)) as caught:
                    lessons.retire(root, CONFIG, key, by)
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(words, str(caught.exception))
            self.assertEqual(path.read_text(), before)
            lessons.retire(root, CONFIG, "new-way")
            for key, by in [("new-way", None), ("old-way", "new-way")]:
                with self.assertRaises(Refuse):
                    lessons.retire(root, CONFIG, key, by)

    def test_a_retired_rule_is_not_promoted(self):
        with project() as root:
            put(root, "docs/agents/lessons.md", lessons_text(("2026-10-02", "b", "web", "- Rule [k]: r [retired]"), ("2026-10-01", "a", "web", "- Rule [k]: r [retired]")))
            with self.assertRaises(Refuse) as caught:
                lessons.promote(root, CONFIG, "k", "walls")
            self.assertIn("k is retired", str(caught.exception))

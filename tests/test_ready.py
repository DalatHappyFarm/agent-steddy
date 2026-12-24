"""The ready audit reads a project and says whether an agent can check its own work there.

It must find the gate command behind one level of indirection, follow a shell script the gate calls,
see the command in the guide, and fail tier 1 when the lint config switches a category off.
A commented-out category does not count, and a missing fixed test environment is reported but is
never a gap on its own: a suite that reads nothing from the environment needs none.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ready  # noqa: E402


def _git_project(d, files):
    subprocess.run(["git", "init", "-q", d], check=True)
    for name, text in files.items():
        path = os.path.join(d, name)
        os.makedirs(os.path.dirname(path), exist_ok=True) if "/" in name else None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    subprocess.run(["git", "-C", d, "add", "-A"], check=True)


GATE = json.dumps({"scripts": {"verify": "pnpm check",
                               "check": "format:check && lint && typecheck && test"}})


class Audit(unittest.TestCase):
    def test_it_finds_the_gate_and_passes_tier_1(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": GATE,
                             "CLAUDE.md": "Run `pnpm verify` before you finish.\n",
                             "a.test.ts": "",
                             "vitest.config.ts": "export default { test: { env: { A: '1' } } }\n"})
            r = ready.scan(d)
            self.assertEqual(r["gate"], "pnpm verify")
            self.assertTrue(all(r["parts"].values()), r["parts"])
            self.assertEqual(ready.tier1_gaps(r), [])

    def test_a_lint_config_that_switches_a_category_off_fails_tier_1(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": GATE,
                             "CLAUDE.md": "Run `pnpm verify`.\n",
                             ".oxlintrc.json": '{"categories": {"correctness": "off"}}\n'})
            r = ready.scan(d)
            self.assertEqual(r["lint_off"], ["correctness"])
            self.assertIn("the lint config switches off: correctness", ready.tier1_gaps(r))

    def test_a_commented_out_category_does_not_count(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": GATE,
                             "CLAUDE.md": "Run `pnpm verify`.\n",
                             ".oxlintrc.json": '{\n  // "correctness": "off"\n  "rules": {}\n}\n'})
            self.assertEqual(ready.scan(d)["lint_off"], [])

    def test_no_fixed_test_environment_is_reported_but_is_not_a_gap(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": GATE,
                             "CLAUDE.md": "Run `pnpm verify`.\n",
                             "vitest.config.ts": "export default { test: { globals: true } }\n"})
            r = ready.scan(d)
            self.assertFalse(r["fixed_env"])
            self.assertEqual(ready.tier1_gaps(r), [])
            self.assertTrue(any("run the suite with the variables blank" in line
                                for line in ready.report(r)))

    def test_a_suite_that_only_mocks_the_database_is_named_a_tier_2_gap(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {
                "package.json": GATE,
                "CLAUDE.md": "Run `pnpm verify`.\n",
                "src/__tests__/order.test.ts": "vi.mock('@/lib/prisma', () => ({}))\n",
            })
            r = ready.scan(d)
            self.assertEqual((r["mocked_db"], r["real_db"]), (1, 0))
            self.assertTrue(any("tier 2 gap" in line for line in ready.report(r)))
            # Tier 2 is a report, never a tier 1 failure.
            self.assertEqual(ready.tier1_gaps(r), [])

    def test_a_test_against_a_real_database_clears_the_tier_2_note(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {
                "package.json": GATE,
                "CLAUDE.md": "Run `pnpm verify`.\n",
                "src/__tests__/order.test.ts": "vi.mock('@/lib/prisma', () => ({}))\n",
                "src/__tests__/integration/order.test.ts": "const url = process.env.TEST_DATABASE_URL\n",
            })
            r = ready.scan(d)
            self.assertEqual((r["mocked_db"], r["real_db"]), (1, 1))
            self.assertFalse(any("tier 2 gap" in line for line in ready.report(r)))

    def test_a_missing_gate_is_the_first_gap(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": json.dumps({"scripts": {"dev": "next dev"}})})
            self.assertEqual(ready.tier1_gaps(ready.scan(d)),
                             ["no single check command (verify / check)"])

    def test_quiet_prints_one_line_a_project(self):
        with tempfile.TemporaryDirectory() as d:
            _git_project(d, {"package.json": GATE, "CLAUDE.md": "Run `pnpm verify`.\n"})
            lines = ready.run([d], quiet=True)
            self.assertEqual(len(lines), 1)
            self.assertIn("tier 1 ok", lines[0])

    def test_a_directory_that_is_not_a_repo_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(ready.run([d]), [f"{d}: not a git repo"])


if __name__ == "__main__":
    unittest.main()

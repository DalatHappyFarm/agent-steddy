#!/usr/bin/env python3
"""Report whether a project gives a coding agent a check it can run on its own.

agent-steddy refuses to merge a branch that has no verifyCommand, because nothing
proves it. This module reports whether that command exists and what it is worth.

Usage:
  agent-steddy ready audit [path ...]   one line per project, then the detail
  agent-steddy ready audit --quiet      the tier 1 verdict only
"""
import json
import os
import re
import subprocess
import sys

# A gate is one command that chains the checks. These names are looked for first.
GATE_NAMES = ("verify", "check", "ci", "all")
PART_PATTERNS = {
    "format": r"\b(format:check|fmt|prettier --check|gofmt|ruff format)\b",
    "lint": r"\b(lint|golangci-lint|eslint|oxlint|biome|ruff check|vet)\b",
    "types": r"\b(typecheck|tsc|mypy|pyright|ty check|go build)\b",
    "test": r"\b(test|pytest|go test|cargo test)\b",
}
E2E_CONFIG = re.compile(r"(playwright|cypress)\.config\.[cm]?[jt]s$")
PROP_LIB = re.compile(r"fast-check|hypothesis|proptest|gopter|quickcheck|jsverify|schemathesis")
MUTATION_LIB = re.compile(r"@stryker-mutator/core|\bmutmut\b|\bcosmic-ray\b|pitest|go-mutesting")
# A lint step says nothing when the config switches its categories off.
LINT_CONFIG = ("\\.oxlintrc\\.json", "biome\\.jsonc?", "eslint\\.config\\.[cm]?[jt]s", "\\.eslintrc(\\.[\\w]+)?")
LINT_OFF = re.compile(r'"(correctness|suspicious|complexity|recommended)"\s*:\s*"(off|none)"')
# A test that mocks the database proves nothing about the real one.
MOCK_DB = re.compile(r"""(vi|jest)\.mock\(\s*['"][^'"]*(prisma|drizzle|db|database|pg|mongoose)"""
                     r"""|monkeypatch\.setattr\([^)]*(session|engine|db)""", re.I)
# A test that talks to a real database, or the config that points it at one.
REAL_DB = re.compile(r"TEST_DATABASE_URL|TESTCONTAINERS|PGlite|pg_tmp|dj_database_url"
                     r"|prisma (db push|migrate deploy)", re.I)
INTEGRATION_PATH = re.compile(r"(^|/)(integration|it)(/|_)|\.integration\.")
# Vitest and Jest read the developer's .env, so a fixed test environment is what makes the suite portable.
TEST_CONFIG = re.compile(r"(vitest|jest)\.config\.[cm]?[jt]s$|^jest\.config\.[cm]?[jt]s$")
TEST_ENV = re.compile(r"\benv\s*:\s*\{|setupFiles")
TEST_FILE = re.compile(
    r"(^|/)(tests?|__tests__|spec|e2e)(/|$)"
    r"|(_test\.(go|py)$|\.test\.[cm]?[jt]sx?$|\.spec\.[cm]?[jt]sx?$|(^|/)test_[^/]*\.py$)")


def _run(args, cwd):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=20)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    except OSError:
        return ""


def strip_comments(text):
    """Drop // and # line comments, so a commented-out option does not count."""
    out = []
    for line in text.splitlines():
        s = line.lstrip()
        if s.startswith("//") or s.startswith("#"):
            continue
        out.append(re.sub(r"\s//.*$", "", line))
    return "\n".join(out)


def make_targets(text):
    """Target names of a Makefile or justfile."""
    return set(re.findall(r"^([A-Za-z][\w:-]*)\s*:(?!=)", strip_comments(text), re.M))


def node_scripts(root):
    try:
        return json.loads(_read(os.path.join(root, "package.json")) or "{}").get("scripts", {})
    except json.JSONDecodeError:
        return {}


def _follow_scripts(root, body, depth=2):
    """Inline the shell scripts the gate calls, so their steps are visible."""
    out = []
    for rel in re.findall(r"(?:bash|sh|\./)\s*([\w./-]+\.sh)", body):
        text = _read(os.path.join(root, rel.lstrip("./")))
        if text:
            out.append(text)
            if depth > 1:
                out.append(_follow_scripts(root, text, depth - 1))
    return " ".join(out)


def find_gate(root, files):
    """Return (command, body) of the single command that runs the checks, or (None, '')."""
    scripts = node_scripts(root)
    for name in GATE_NAMES:
        if name in scripts:
            body = scripts[name]
            # follow one level of indirection: "verify": "pnpm check && ..."
            for inner in re.findall(r"(?:pnpm|npm run|yarn|bun run)\s+([\w:-]+)", body):
                body += " " + scripts.get(inner, "")
            return f"pnpm {name}", body + " " + _follow_scripts(root, body)
    for runner, fname in (("make", "Makefile"), ("just", "justfile"), ("just", "Justfile")):
        if fname in files:
            text = _read(os.path.join(root, fname))
            targets = make_targets(text)
            for name in GATE_NAMES:
                if name in targets:
                    return f"{runner} {name}", text + " " + _follow_scripts(root, text)
    return None, ""


def gate_parts(body):
    """Which of format, lint, types, test the gate command actually runs."""
    body = strip_comments(body)
    return {k: bool(re.search(p, body, re.I)) for k, p in PART_PATTERNS.items()}


def stack_of(files):
    s = []
    if "package.json" in files:
        s.append("node")
    if "go.mod" in files:
        s.append("go")
    if {"pyproject.toml", "requirements.txt", "setup.py"} & set(files):
        s.append("python")
    return s or ["unknown"]


def scan(root):
    root = os.path.abspath(os.path.expanduser(root))
    tracked = _run(["git", "-C", root, "ls-files"], root).splitlines()
    if not tracked and not os.path.isdir(os.path.join(root, ".git")):
        return None
    top = {f for f in tracked if "/" not in f}
    cmd, body = find_gate(root, top)
    parts = gate_parts(body) if cmd else dict.fromkeys(PART_PATTERNS, False)

    guide = ""
    for name in ("CLAUDE.md", "AGENTS.md"):
        guide += _read(os.path.join(root, name))
    # "@AGENTS.md" style include
    for inc in re.findall(r"^@([\w./-]+)$", guide, re.M):
        guide += _read(os.path.join(root, inc))
    # The guide may name the script the gate calls instead of the gate name.
    aliases = ([cmd] if cmd else []) + re.findall(r"[\w./-]+\.sh", body or "")
    documented = any(re.search(r"(pnpm|npm run|yarn|bun run|make|just|bash|sh|\./)\s*"
                               + re.escape(a.split()[-1]), guide) for a in aliases)

    e2e_cfgs = [f for f in tracked if E2E_CONFIG.search(f)]
    hermetic = any("webServer" in strip_comments(_read(os.path.join(root, f))) for f in e2e_cfgs)
    seed = any(re.search(r"seed", f, re.I) for f in tracked) or "seed" in body.lower()

    deps = "".join(_read(os.path.join(root, f)) for f in
                   ("package.json", "go.mod", "go.sum", "pyproject.toml", "requirements.txt")
                   if f in top)
    lint_cfgs = [f for f in tracked if any(re.search(p + "$", f) for p in LINT_CONFIG)]
    lint_off = sorted({m.group(1) for f in lint_cfgs
                       for m in LINT_OFF.finditer(strip_comments(_read(os.path.join(root, f))))})

    test_cfgs = [f for f in tracked if TEST_CONFIG.search(f)]
    fixed_env = any(TEST_ENV.search(strip_comments(_read(os.path.join(root, f)))) for f in test_cfgs)

    # Tier 2: how many test files mock the database, and how many touch a real one.
    ci_files = [f for f in tracked if f.startswith(".github/workflows/") or f == ".gitlab-ci.yml"]
    test_files = [f for f in tracked if TEST_FILE.search(f)]
    mocked_db = real_db = 0
    for f in test_files:
        text = _read(os.path.join(root, f))
        if MOCK_DB.search(text):
            mocked_db += 1
        if REAL_DB.search(text) or INTEGRATION_PATH.search(f):
            real_db += 1
    # The config or the CI job that points a suite at a real database counts too.
    for f in test_cfgs + ci_files:
        if REAL_DB.search(_read(os.path.join(root, f))):
            real_db = max(real_db, 1)

    return dict(
        root=root, name=os.path.basename(root), stack=stack_of(top), files=len(tracked),
        gate=cmd, parts=parts,
        documented=documented,
        tests=sum(1 for f in tracked if TEST_FILE.search(f)),
        e2e=len(e2e_cfgs), hermetic=hermetic, seed=seed,
        prop=bool(PROP_LIB.search(deps)),
        mutation=bool(MUTATION_LIB.search(deps)),
        lint_off=lint_off, has_env=any(f == ".env.example" or f.startswith(".env") for f in top),
        fixed_env=fixed_env, test_cfgs=len(test_cfgs),
        mocked_db=mocked_db, real_db=real_db,
        ci=[f for f in tracked if f.startswith(".github/workflows/") or f == ".gitlab-ci.yml"],
    )


def tier1_gaps(r):
    """What tier 1 is missing. Empty list means the gate is in place."""
    gaps = []
    if not r["gate"]:
        gaps.append("no single check command (verify / check)")
        return gaps
    for part, ok in r["parts"].items():
        if not ok:
            gaps.append(f"the gate does not run {part}")
    if not r["documented"]:
        gaps.append(f"`{r['gate']}` is not written in CLAUDE.md or AGENTS.md")
    if r["lint_off"]:
        gaps.append("the lint config switches off: " + ", ".join(r["lint_off"]))
    # A missing fixed environment is not a gap on its own: a suite that reads nothing from the
    # environment needs none. Only a real run with the variables blank settles it, so the report
    # prints the facts and the skill asks for that run.
    return gaps


def report(r):
    """The detail block for one project, as lines."""
    y = lambda b: "yes" if b else "no"
    out = [f"== {r['name']}  [{'+'.join(r['stack'])}, {r['files']} files]",
           f"   gate       : {r['gate'] or 'MISSING'}"
           + (f"  ({', '.join(k for k, v in r['parts'].items() if v) or 'runs nothing known'})"
              if r["gate"] else ""),
           f"   in guide   : {y(r['documented'])}",
           f"   tests      : {r['tests']} files",
           f"   database   : {r['real_db']} test file touches a real one, {r['mocked_db']} mock it"
           + ("   <- tier 2 gap: nothing proves the queries run"
              if r["mocked_db"] and not r["real_db"] else ""),
           f"   e2e        : {r['e2e']} config, hermetic={y(r['hermetic'])}, seed={y(r['seed'])}",
           f"   property   : {y(r['prop'])}",
           f"   mutation   : {y(r['mutation'])}",
           f"   lint off   : {', '.join(r['lint_off']) or 'nothing'}",
           f"   test env   : fixed={y(r['fixed_env'])}  (.env in repo: {y(r['has_env'])})"
           + ("   <- run the suite with the variables blank" if not r["fixed_env"] else ""),
           f"   ci         : {len(r['ci'])} workflow"]
    gaps = tier1_gaps(r)
    out.append("   tier 1     : " + ("PASS" if not gaps else "FAIL"))
    out += [f"     - {g}" for g in gaps]
    return out


def run(paths, quiet=False):
    """Lines for the CLI. One verdict a project with quiet, else the detail block."""
    out = []
    for path in paths or ["."]:
        r = scan(path)
        if r is None:
            out.append(f"{path}: not a git repo")
            continue
        if quiet:
            gaps = tier1_gaps(r)
            out.append(f"{r['name']}: " + ("tier 1 ok" if not gaps else "; ".join(gaps)))
        else:
            out += report(r)
    return out


def main(argv):
    for line in run([a for a in argv if not a.startswith("-")], "--quiet" in argv):
        print(line)


if __name__ == "__main__":
    main(sys.argv[1:])

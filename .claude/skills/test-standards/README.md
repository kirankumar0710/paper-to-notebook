# test-standards: user guide

A Claude Code skill that sets up, writes, audits and maintains tests to one
standard, in any project. This guide explains what it does and what
happens, step by step, when you run each command.

`SKILL.md` is the skill's own instructions (written for Claude); this file
is for you.

## Contents

1. [What it gives a project](#1-what-it-gives-a-project)
2. [Install](#2-install)
3. [Commands](#3-commands)
   - [Set up testing](#set-up-testing)
   - [Write tests for existing code](#write-tests-for-existing-code)
   - [Add tests for a change](#add-tests-for-a-change)
   - [Audit the tests](#audit-the-tests)
   - [Fix a failing or flaky test](#fix-a-failing-or-flaky-test)
   - [Update the testing docs](#update-the-testing-docs)
4. [The testing profile](#4-the-testing-profile)
5. [Day-to-day commands](#5-day-to-day-commands)
6. [What the skill never does](#6-what-the-skill-never-does)
7. [Inside the skill](#7-inside-the-skill)

## 1. What it gives a project

| Part | What it is |
|---|---|
| **Levels** | Every test is `unit`, `integration` or `e2e` (browser). Unlabelled tests are `unit`. |
| **Type labels** | On top of a level: `security`, `property` (generated inputs), `contract` (real SDK, fake network), `accessibility` (WCAG checks). |
| **Rules** | Tests pass in any order, finish within a timeout, use no real keys or money, and keep branch coverage at the project's floor. |
| **Progress for slow tests** | In verbose runs (`scripts/check.sh`, `scripts/e2e.sh`), a test still running after 3 seconds prints a dot every 2 seconds and the elapsed time every 30 (`test_x ........... 30s .. PASSED`), so slow is visibly not hung. Built into the shared test setup: every test gets it, nothing to add per test. |
| **`scripts/check.sh`** | Lint (with security rules), format, type check, dependency audit, Semgrep, tests with coverage, then a coloured summary. CI runs the same script. |
| **`scripts/e2e.sh`** | Browser tests, by hand only; asks for any key it needs. Only for projects with a UI. |
| **`scripts/mutation.sh`** | Mutation testing of the security-critical modules: shows whether the tests would notice those checks breaking. |
| **CI** | `check.sh` on every supported language version, then mutation testing with a minimum score. |

Which parts a project gets depends on what it is (see §4): a library gets
no browser tests, a project that calls no external API gets no contract
tests.

Today there is a **Python** pack. Other languages have a tool mapping
(`references/adding-a-language.md`); their pack is written the first time
the skill is used in such a project.

## 2. Install

Copy the folder into the project:

```bash
cp -r .claude/skills/test-standards  /path/to/project/.claude/skills/
```

or once into `~/.claude/skills/` to have it in every project on your
machine. Start (or restart) Claude Code in the project; `/skills` lists
it.

You can run it with `/test-standards <what you want>`, or just ask in
plain words ("add tests for the upload endpoint"); the skill is picked up
either way.

## 3. Commands

Each command below shows what you type and what happens. Claude stops
and asks you at the points marked **you confirm**.

### Set up testing

```
/test-standards set up testing
```

For a new project, or one whose tests don't follow the standard yet.

1. **Identifies the project.** Reads the language files, dependencies,
   folders and any existing tests, CI and scripts, and works out: is
   there a browser UI, an HTTP API, a CLI; does it call external APIs;
   where does untrusted input come in; which code is security-critical;
   which language versions are supported.
2. **Shows the testing profile:** each standard marked *applies* or *n/a*
   with a reason, plus the proposed mutation scope, coverage floor and
   any secrets E2E would need (example in §4). **You confirm** or correct
   it.
3. **Records the profile** in the project's `CLAUDE.md` under "Testing
   profile", so later sessions use it instead of guessing again.
4. **Creates only what the profile needs**, from the language pack:
   - `tests/` and `tests/conftest.py` (levels, labels, per-label
     summary);
   - test settings in `pyproject.toml` (markers, random order, timeout,
     branch coverage, mypy, mutmut);
   - `check.sh`, `mutation.sh`, and `e2e.sh` only with a UI;
   - `.github/workflows/ci.yml` (version matrix, mutation job);
   - `.gitignore` entries.

   Files that already exist are **merged into**, not replaced.
5. **Runs `scripts/check.sh`** for a baseline and fixes what the tools report
   (lint, format, type errors).
6. **Sets the coverage floor at today's measured coverage** (rounded
   down), so CI is green from the start instead of failing at 95%.
7. **Runs `scripts/mutation.sh`** and sets the CI minimum a few points below the
   score.
8. **Reports the baseline:** each check's result, coverage, mutation
   score, and the untested areas, and suggests [writing tests for
   existing code](#write-tests-for-existing-code) next.

It sets up the structure; it does not write tests for your existing code
in the same step. That is the next command, so you can review the
structure first.

### Write tests for existing code

```
/test-standards write tests for the existing code
/test-standards raise coverage to 95%
```

For a codebase with few tests, after set-up.

1. **Measures** coverage and lists untested modules and functions.
2. **Plans batches by risk**, not by file order:
   1. security code and parsers of untrusted input: example tests and
      property tests;
   2. core logic and endpoints: unit and integration tests;
   3. calls to external APIs: contract tests;
   4. the UI: E2E tests, if the project has one.

   **You confirm** the plan (or reorder it).
3. **Writes one batch,** runs `scripts/check.sh` until it passes, and stops so
   you can review it as its own change.
4. **Raises the coverage floor** to the new measured value.
5. **Repeats** with the next batch until the target (95% by default).

If a new test shows the code is wrong, Claude reports it as a bug and
fixes the code with your OK, rather than writing a test that locks the
wrong behaviour in.

### Add tests for a change

```
/test-standards add tests for the new upload endpoint
```

Or simply ask for the change "with tests".

1. Finds the test file for that feature (or creates one).
2. Picks the level and labels from the change:

   | You changed | Tests written |
   |---|---|
   | a function with logic | unit tests: normal, edge and error cases |
   | an endpoint | integration test; if it changes state, costs money or runs code, a `security` test that a cross-site request is refused |
   | a validator, parser or filter | example tests and a `property` test |
   | an external API call | a `contract` test with the real SDK |
   | a UI view | E2E test; the `accessibility` test covers it |
   | a bug fix | a test that fails without the fix |

3. Reuses existing fakes and fixtures; names tests after the behaviour.
4. Runs `scripts/check.sh`, and `scripts/mutation.sh` if a mutation-tested module
   changed.

### Audit the tests

```
/test-standards audit our tests
/test-standards what test standards are we missing?
```

1. Identifies the project (uses the saved profile if there is one).
2. Checks 15 standards (`references/audit-checklist.md`): labels, check
   script = CI, branch coverage, random order, timeouts, type checking,
   version matrix, security tests per defence, property, contract, E2E,
   accessibility, mutation, no real keys, docs.
3. Reports the gaps **ranked by value for this project**, marks standards
   that don't apply as n/a, and says which to add now and which can wait.

It changes nothing; ask it to add the ones you want.

### Fix a failing or flaky test

```
/test-standards test_tabs_switch_panels fails sometimes
```

1. Reproduces it: with the random-order seed from the failing run, alone,
   then with its neighbours.
2. Finds the cause: shared state left by another test (reset it in a
   fixture), a timing wait (wait on a condition instead), or a real bug.
3. Fixes the cause. It never weakens the assertion or adds a retry to
   make the test pass.

### Update the testing docs

```
/test-standards update the testing docs
```

Counts tests per file and label (`marker_counts.py`) and updates the
project's testing page and README with the new numbers and commands.

## 4. The testing profile

Written to the project's `CLAUDE.md` during set-up. Example for a
Python library that parses user input and calls no external API:

```markdown
## Testing profile

- Language: Python 3.11–3.13 (pack: python)
- unit, integration: apply
- e2e, accessibility: n/a (no browser UI)
- contract: n/a (no external API clients)
- property: applies (parses user-supplied config and paths)
- security: applies (path checks in loader.py)
- mutation: applies; scope loader.py, validators.py; CI minimum 70%
- coverage floor: 82% (measured at set-up), target 95%
- real secrets in tests: none
```

Edit it by hand if it is wrong; the skill follows what is written there.

## 5. Day-to-day commands

| Command | Runs |
|---|---|
| `scripts/check.sh` | everything CI runs; ends with a summary |
| `scripts/check.sh --fix` | auto-fixes lint and formatting first |
| `uv run pytest -m unit` | the fast subset while working |
| `uv run pytest -m "security and property"` | any combination of labels |
| `uv run pytest --randomly-seed=last` | repeats the last test order |
| `scripts/e2e.sh` | browser tests (asks for keys it needs) |
| `scripts/mutation.sh` | mutation score and survivors |

## 6. What the skill never does

- Commit, push or merge: it lists the changed files and suggests a commit
  message.
- Put a real key in a test or a file; tests that need one skip without
  it, and `scripts/e2e.sh` reads keys without echoing them.
- Run E2E or real-key tests in CI.
- Weaken a check to make it pass: no lowered thresholds without telling
  you, no blanket ignores, no retries around flaky tests.
- Overwrite your existing test setup: it merges into it.

## 7. Inside the skill

```
test-standards/
├── README.md                     # this guide
├── SKILL.md                      # instructions for Claude: the core
├── references/                   # read by Claude only when needed
│   ├── property-testing.md
│   ├── contract-testing.md
│   ├── e2e-and-accessibility.md
│   ├── mutation-testing.md
│   ├── audit-checklist.md
│   └── adding-a-language.md      # tool table: Python, JS/TS, Go
└── languages/python/
    ├── guide.md                  # Python tools, patterns, gotchas
    ├── templates/                # check.sh, mutation.sh, e2e.sh,
    │                             # conftest.py, pyproject-testing.toml,
    │                             # ci.yml
    └── scripts/marker_counts.py  # tests per file and label
```

To change the standard for every project, edit the skill and copy it
again. To change it for one project, edit that project's `CLAUDE.md`
(the profile and project values), not the skill.

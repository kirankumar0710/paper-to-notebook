---
name: test-standards
description: How tests are organised, written, run and kept healthy, in any language. A generic core (test levels, type labels, rules, one check script that CI also runs, E2E by hand, property, contract, accessibility and mutation testing) plus a language pack with tools and templates (Python today). Use whenever writing, adding, fixing, moving or reviewing a test; setting up testing, check.sh, e2e.sh, mutation.sh, coverage or CI test jobs in a project; writing tests for existing untested code or raising coverage; choosing pytest markers or test labels; when a test is flaky, order-dependent or slow; when asked what test standards are missing or to audit a test suite; and after adding a validator, endpoint, provider call or dashboard view that needs tests, even if the user just says "add tests" or "make sure it's tested".
---

# Test standards

One way to organise and maintain tests that works in any project. The
**core** (this file) is language-independent: what kinds of tests exist,
how they are labelled, the rules they follow, and how they run. A
**language pack** maps the core onto real tools and gives templates:

| Language | Detect by | Read |
|---|---|---|
| Python | `pyproject.toml`, `setup.py`, `*.py` | `languages/python/guide.md` |
| Other (JS/TS, Go, …) | `package.json`, `go.mod`, … | `references/adding-a-language.md` |

A project can use more than one pack (a Python API with a JS frontend).
Read the pack for the code you are testing.

**Project-specific values** (which modules are mutation-tested and the
minimum score, which tests spend real money, extra fixtures, the coverage
floor) belong to the project, not to this skill: read them from the
project's `CLAUDE.md`, its config (`pyproject.toml`, `package.json`) and
its scripts. If they are not written down, ask, then write them down
there.

## 0. Identify the project

Not every standard fits every project: a library has no browser to test,
a tool that calls no external API needs no contract tests. Before setting
up or auditing, build the project's **testing profile**. If `CLAUDE.md`
already has a "Testing profile" section, use it (and update it if the
project has changed) instead of detecting again, so every session gives
the same answer.

| Look for | Signals | Decides |
|---|---|---|
| Language(s) | `pyproject.toml`, `package.json`, `go.mod`, file extensions | which pack(s) to read |
| A browser UI | HTML/JS/CSS served by the app, a frontend framework, a `static/` or `templates/` folder | `e2e`, `accessibility`, `scripts/e2e.sh`, Playwright |
| An HTTP API | a web framework (FastAPI, Flask, Django, Express) | integration tests through the app; cross-site tests for state-changing endpoints |
| A CLI | console scripts, `argparse`/`click`/`typer` | integration tests running the real command |
| External APIs | SDKs or HTTP clients in the dependencies (anthropic, openai, stripe, boto3, …) | `contract` tests |
| Untrusted input | uploads, URLs, headers, IDs, file names, model output, parsers | `property` tests; mutation scope |
| Security-critical code | auth, origin/host checks, path checks, sandboxing, filters | `security` label; mutation scope |
| Real secrets or cost | tests that need the user's key or spend money | opt-in E2E only, skip without the key |
| Existing setup | a tests folder, runner config, markers, CI files, check scripts, coverage settings | merge with it; never replace it wholesale |
| Supported versions | `requires-python`, `engines` | the CI matrix |

Write the profile as a short list: each standard **applies** or **not
applicable**, with a one-line reason, plus the mutation scope, coverage
floor and the secrets E2E needs. Show it to the user and get their OK
before changing files, then save it in `CLAUDE.md` under "Testing
profile". Standards marked not applicable are skipped in set-up and
reported as "n/a", not as gaps, in an audit.

## 1. Levels: every test has exactly one

| Level | What it exercises | Runs in CI |
|---|---|---|
| `unit` | One function or class; fakes for everything around it. No server, subprocess or network. The default: an unlabelled test is a unit test. | yes |
| `integration` | Several real parts together: the HTTP app in-process, a real subprocess, a local server, or a real third-party SDK over a mock network. | yes |
| `e2e` | The real UI in a real (headless) browser against a live server, as a user would. | **no**: by hand (`scripts/e2e.sh`) |

Labels, not folders: most source files need tests at several levels, and
one file per feature is easier to find than one tree per level. E2E is the
exception (its own folder), because it needs a browser and is excluded by
default.

## 2. Type labels: added on top of a level

| Label | Means | Where |
|---|---|---|
| `security` | Tests a security defence; would fail if the defence were removed. | any file |
| `property` | Property-based: one rule checked against hundreds of generated inputs. | `test_properties.*` |
| `contract` | Our code against the real SDK/client of an external API, with only the network faked in the API's wire format. | `test_contract.*` |
| `accessibility` | The UI against axe-core's WCAG A/AA rules (also `e2e`). | e2e folder |

Labels combine with levels and each other: run `security and property`,
or `unit and not security`. Register every label so a typo is an error,
and print a per-label count at the end of each run (the Python template
does both).

## 3. Rules every test follows

Each rule exists because breaking it hides bugs or wastes someone's time.

- **Passes in any order.** Tests run shuffled. A test that only passes
  after another has run is testing leftovers, not code. Reset shared
  state (module-level caches, registries, env vars) in a fixture; never
  rely on order. When an order-dependent failure appears, reproduce it
  with the printed seed before fixing.
- **Finishes within a timeout** (120 s by default). A hung subprocess
  should fail in minutes, not hold CI for hours. Slower tests (e.g. a real
  model) set their own, longer limit, and a clearer wait inside the test
  should fail first. With `-v`, a test still running after 3 s prints
  progress dots (elapsed time every 30 s), so slow is visibly not hung.
- **No real secrets, no real cost, no network** outside the opt-in E2E
  tests. Use placeholder keys that look fake (`sk-…-not-a-real-key`).
  Tests that need a real key skip themselves when it is missing, so they
  can never fail by accident.
- **Cost and timing are information, not pass/fail.** Record them (the
  run summary prints them); asserting on them makes tests flaky.
- **Branch coverage at or above the project's floor** (95% by default).
  Coverage of branches, not lines, so both sides of `if a or b` count.
  Coverage says code ran, not that it is checked; mutation testing (§6)
  covers that.
- **Fakes at the boundary, real parts inside.** Fake the model, the paid
  API, the remote server. Keep real what the test is about: the sandbox
  subprocess, the HTTP app with its middleware, the browser.
- **New code comes with its tests,** at the right level and with the right
  labels, in the same change.

## 4. One script runs everything CI runs

`scripts/check.sh` (template in the language pack) runs, in order: lint
(including security rules), format check, type check, dependency audit,
static security analysis (Semgrep), and the tests with coverage. It keeps
going after a failure so one run reports everything, and ends with a
summary: each check, its type, result, counts and time; green when all
pass. In CI it also writes the summary to the run's page. CI calls the
same script, so "passes locally" means "passes in CI".

CI additionally runs:
- the check script on **every language version the project supports**
  (not just one), with fail-fast off;
- **mutation testing** (§6) after the checks pass, failing below the
  project's minimum score.

CI never runs E2E: it needs a browser, and some E2E tests need the
user's own keys. See `references/e2e-and-accessibility.md` for `scripts/e2e.sh`.

## 5. Choosing what to write

| You added or changed… | Write |
|---|---|
| a function with logic | unit tests: normal, edge and error cases |
| an endpoint | integration test through the app; if it changes state, costs money or runs code, a `security` test that a cross-site request is refused before any work |
| a validator, parser or filter for untrusted input (headers, URLs, paths, IDs, package names, file names) | example tests **and** a `property` test stating the rule for any input → `references/property-testing.md` |
| how the code calls an external SDK/API | a `contract` test with the real SDK over a mock transport → `references/contract-testing.md` |
| a UI view, colour or layout | E2E test of the behaviour; the `accessibility` test covers the new view if it is on a tab the test visits → `references/e2e-and-accessibility.md` |
| code in a mutation-tested module | run the mutation script; add tests for any survivor inside a check → `references/mutation-testing.md` |
| a bug fix | a test that fails without the fix, named after the behaviour |

## 6. Workflows

**Add a test.** Find the file for the feature. Pick the level, then any
type labels. Use an existing fake or fixture before writing a new one.
Name the test after the behaviour (`test_cross_site_post_is_refused`), not
the function. Run the check script.

**Set up a project** ("set up testing").
1. Identify the project (§0); confirm the profile with the user.
2. Read the language pack. Copy only the templates the profile needs (no
   `e2e.sh` or browser dependencies without a UI). Where the project
   already has a file (`conftest.py`, CI workflow, lint config), merge the
   missing parts into it rather than overwriting. For the test runner's
   shared setup that means all of: the default `unit` level, the
   per-label summary, the run report for `scripts/e2e.sh`, and the
   progress dots for slow tests (in Python, the hooks and `Heartbeat` in
   the template `conftest.py`).
3. Adapt the placeholders: package names, mutation scope, secrets.
4. Run the check script. Set the coverage floor to the measured value
   (rounded down), not straight to 95%, so CI is green from the start.
5. Run the mutation script; set the CI minimum a few points below the
   score.
6. Report the baseline (checks, coverage, mutation score, what is
   untested) and suggest bringing existing code up to standard next.

**Bring existing code up to standard** ("write tests for the code",
"raise coverage"). For a project with few tests:
1. Measure coverage and list untested modules and functions.
2. Rank by risk, not by file order: security code and parsers of
   untrusted input first (example + property tests); then core logic and
   endpoints (unit + integration); then external API calls (contract);
   then the UI (E2E), if the profile has one.
3. Work in batches, one area at a time; each batch ends with the check
   script passing and is a change the user can review on its own. Show
   the plan for the batches before starting.
4. After each batch raise the coverage floor to the new measured value.
   Stop at the target (95% by default).
5. Test the behaviour the code is meant to have. If a new test shows the
   code is wrong, report it as a bug and fix the code (with the user's
   OK); don't write a test that locks the wrong behaviour in.

**Audit a test suite** ("what are we missing?"). Identify the project
(§0), then follow `references/audit-checklist.md`: it lists each
standard, how to check it, and its typical payoff. Report gaps ranked by
value for this project, mark standards that don't apply as n/a, and say
which are worth adding now.

**Fix a failing or flaky test.** Reproduce first (same seed, same test
alone, then with its neighbours). Order dependence → reset the shared
state in a fixture. Timing → wait on a condition, not a sleep. Never
weaken the assertion or add a retry to make it pass.

**Keep docs in step.** When counts or structure change, update the
project's testing doc and README (in this repo: `docs/testing.html`,
built from per-file label counts; the Python pack has a script that
prints them).

## 7. Limits

- Don't commit, push or merge; list the changed files and suggest a
  commit message (the project's `CLAUDE.md` may say more).
- Don't make a check pass by weakening it: no lowered coverage floor or
  mutation minimum without telling the user why, no blanket ignores, no
  retries around flaky tests, no skipped tests to get green.
- Don't run E2E or real-key tests unless the user asks.

`README.md` in this folder is the user guide (commands and what each
does); keep it in step when the workflows change.

## 8. When a new standard finds something

Property, contract, accessibility and mutation tests usually find real
bugs on their first run. Treat each find as a bug: fix the code (not the
test), add an example test that pins it, and note it in the testing doc so
the value of the standard is visible.

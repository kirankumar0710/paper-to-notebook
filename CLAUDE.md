# Paper to Notebook

FastAPI server and browser dashboard that turns a research paper PDF (or
an arXiv link) into a Google Colab notebook using an LLM. See README.md
for the architecture; `config.toml` holds provider defaults.

## Git: never commit or push

- Do not run `git commit`, `git push`, `git merge`, `git rebase`,
  `git reset` or any other command that changes git history or the
  remote. The user reviews and commits every change themselves.
- Read-only git commands (`status`, `diff`, `log`, `show`) are fine.
- When work is done, say which files changed and suggest a commit
  message; leave staging and committing to the user.
- Never suggest `--no-verify` or any other way around checks.

## Checks: run before saying work is done

Run `scripts/check.sh` (or `make check`) after every change. It runs the
same checks as CI (`.github/workflows/ci.yml`), and the work is not
finished until it passes:

1. `ruff check .`: lint, including the `S` (bandit) security rules
2. `ruff format --check .`: formatting
3. `mypy`: type check of the app code (`[tool.mypy]`)
4. `pip-audit`: known vulnerabilities in dependencies
5. `semgrep --config auto`: security patterns in Python, the dashboard's
   JS/HTML, shell and the CI workflow (needs network)
6. `pytest tests/ --cov`: tests in random order, with branch coverage of
   at least 95%

CI also runs these on Python 3.11, 3.12 and 3.13, then `scripts/mutation.sh
--min 70` (mutation testing of the security modules, about a minute).
Run `scripts/mutation.sh` after changing a module in `[tool.mutmut]`
`only_mutate`, and add tests for any survivor inside a check.

`scripts/check.sh --fix` auto-fixes lint and formatting first.

- Ruff rules are configured in `pyproject.toml` (`[tool.ruff.lint]`).
  Fix the code rather than changing the rules.
- Add `# noqa: <code>` only for a false positive, on that one line,
  with a short reason. Never add a blanket `noqa` or a new ignore.
- For a semgrep finding, fix the code. Only if the behaviour is intended
  (e.g. the run check executing notebook code), add
  `# nosemgrep: <rule>` on the line before, with a reason.
- If pip-audit reports a vulnerability, raise that package's minimum
  version in `pyproject.toml` to the fixed release.
- New code needs tests; keep coverage at 95% or more.
- Mark tests by level: unmarked tests are `unit`; add
  `@pytest.mark.integration` (TestClient, subprocess, local server, real
  SDK over a mock transport) or `@pytest.mark.e2e` (browser,
  `tests/e2e/`). Add type markers on top: `security` (tests a defence),
  `property` (Hypothesis, `tests/test_properties.py`), `contract` (real
  SDK, `tests/test_contract.py`), `accessibility` (axe-core, E2E). Run a
  group with `uv run pytest -m <marker>`.
- A new validator or filter for untrusted input gets a property test; a
  change to how a provider calls its SDK gets a contract test.
- Tests must pass in any order (pytest-randomly; reproduce with
  `--randomly-seed=<seed>`) and within the 120 s timeout; never reset
  shared state by relying on order.
- E2E tests are excluded by default (`scripts/check.sh`, CI) and run by hand
  with `scripts/e2e.sh`; two of them call the user's real provider, so don't
  run `scripts/e2e.sh` or `pytest -m e2e` with a real key unless asked.

## Tooling

- Use uv: `uv sync --extra dev`, then `uv run <tool>`. Don't use bare
  `pip install`.
- Python 3.11+, line length 79.
- `uv.lock` is git-ignored; don't commit it.

## Code

- `example/` holds LLM-generated notebooks kept exactly as generated;
  don't edit or lint them.
- Never log, print or hard-code API keys; use `util.log.mask_secret`.
- Dashboard UI work (`api/static/`) follows the
  `paper-notebook-ui-design` skill.
- Test work (writing, fixing or reviewing tests, check.sh, e2e.sh,
  mutation.sh, coverage, CI test jobs, auditing the suite) follows the
  `test-standards` skill; this file holds the project-specific values
  (markers, mutated modules and minimum, real-key E2E rule).
- Security-sensitive work (endpoints, running code or subprocesses,
  paths and downloads, API keys, fetched URLs, dashboard code showing
  server or model data, CI, dependencies, triaging findings) follows the
  `security-hardening` skill.

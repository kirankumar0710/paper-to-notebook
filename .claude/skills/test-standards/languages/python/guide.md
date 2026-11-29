# Python pack

The core standards (`../../SKILL.md`) with pytest and uv. Proven in
paper-to-notebook; templates are in `templates/`, helper scripts in
`scripts/`.

## Tools

| Concept | Tool and setting |
|---|---|
| Runner, labels | pytest markers, registered in `pyproject.toml`, `--strict-markers` |
| Default `unit` | `pytest_collection_modifyitems` in `tests/conftest.py` |
| Per-label summary | `pytest_terminal_summary` prints "Tests by type: …" |
| Progress dots | `Heartbeat` in conftest: with `-v`, dots for a test still running after 3 s; writes with capture paused (`capturemanager.global_and_fixture_disabled()`) |
| Random order | pytest-randomly (on by default once installed) |
| Timeout | pytest-timeout, `timeout = 120`; `@pytest.mark.timeout(N)` per test |
| Coverage | pytest-cov, `branch = true`, `fail_under = 95` |
| Property | Hypothesis; profile in conftest (`deadline=None`, 200 examples) |
| Contract | real SDK + `httpx.MockTransport` (or `httpx2`, see below) |
| Types | mypy on the app packages (`[tool.mypy] files`) |
| Lint, format | ruff with the `S` (bandit) rules; ruff format |
| Audit | `uvx pip-audit` on `uv export` output |
| SAST | `uvx semgrep scan --config auto` |
| Mutation | mutmut 3 (`[tool.mutmut]`), `scripts/mutation.sh` |
| E2E | Playwright sync API, `channel="chrome"` then Chromium |
| Accessibility | axe-playwright-python (`Axe().run(page, options=…)`) |
| Package manager | uv: `uv sync --extra dev`, `uv run <tool>` |

## Templates

| File | Copy to | Adapt |
|---|---|---|
| `pyproject-testing.toml` | merge into `pyproject.toml` | package names, mutated modules, coverage floor |
| `conftest.py` | `tests/conftest.py` | add the project's isolation fixtures at the end |
| `check.sh` | `scripts/` | step list if the project lacks a tool (e.g. no semgrep) |
| `mutation.sh` | `scripts/` | nothing; it reads `[tool.mutmut]` |
| `e2e.sh` | `scripts/` | `REQUIRED` / `SECRETS`; add a summary printer if useful |
| `ci.yml` | `.github/workflows/ci.yml` | branches, Python versions, mutation minimum |

Put the scripts in `scripts/` (each one changes to the repo root first,
so it runs from anywhere) and make them executable (`chmod +x`). A
`Makefile` with short aliases (`make check`, `make e2e`) is optional.
After copying, run
`scripts/check.sh`, fix what it finds, then `scripts/mutation.sh` to set the minimum.

## Patterns

**Markers on a whole module or class.**
`pytestmark = [pytest.mark.contract, pytest.mark.integration]` at module
level; `@pytest.mark.security` on a class marks every method.

**Live server for E2E.** `uvicorn.Server(uvicorn.Config(app, host=
"127.0.0.1", port=free_port))` in a daemon thread; wait for
`server.started`; set `should_exit` in teardown. Override expensive
dependencies with `app.dependency_overrides`, and clear them after.
Reset module-level state (`monkeypatch.setattr(module, "_cache", {})`)
in the server fixture.

**Contract test client.** Recent Anthropic and OpenAI SDKs reject an
`httpx.Client` and need `httpx2.Client(transport=httpx2.MockTransport(fn))`;
check `_base_client.py` for which one the SDK imports. Pass
`_strict_response_validation=True` and `max_retries=0`. Google GenAI
takes `HttpOptions(httpx_client=...)`.

**Property test settings.** Register and load a Hypothesis profile in
conftest; use `st.from_regex(..., fullmatch=True)` for valid values and
`st.one_of(st.sampled_from(metachars), st.characters(codec="utf-8"))` for
hostile text. For Starlette/FastAPI dependencies, build a
`starlette.requests.Request` from a scope dict with the headers.

**Reproducing order failures.** `uv run pytest --randomly-seed=<seed
printed at the top>`; `--randomly-seed=last` repeats the last run.

**Real-key E2E tests.** A fixture calls the provider factory and
`pytest.skip(...)` on its configuration error, so the test can't run (or
fail) without a key. Record cost with the `run_note` fixture from the
conftest template; never assert on it.

**Counting tests for docs and audits.**
`PYTHONPATH=<pack>/scripts uv run pytest -p marker_counts --co -q -m ""
-p no:randomly` prints files × markers; `COUNT_OUT=counts.json` saves
them.

## Gotchas

- A later `-m` overrides the `-m "not e2e"` in `addopts`, which is how
  `scripts/e2e.sh` selects E2E tests.
- Playwright `wait_for_function` uses `eval`; a strict CSP blocks it.
  Use `expect(locator)` waits.
- Coverage drops a little when switching to branch mode; measure before
  raising the floor.
- mutmut needs fork (macOS/Linux) and copies `source_paths` into
  `mutants/`: include every package the mutated modules import, and
  data files the tests read in `also_copy`.
- `uv` warns when an unrelated `VIRTUAL_ENV` is active; harmless.

# Adding a language pack

The core standards don't change between languages; the tools do. A pack
is `languages/<name>/guide.md` (the mapping below filled in, with the
project-proven settings) plus `templates/` (the files a new project
copies). Write a pack when it is first used in a real project, and test
its templates there; until then this table is the guide.

| Concept | Python (pack exists) | JS / TS | Go |
|---|---|---|---|
| Runner, labels | pytest + markers (`--strict-markers`) | Vitest/Jest + tags or `describe` prefixes | `go test` + build tags / `-run` |
| Default level = unit | conftest hook | config `include` + naming | package tests |
| Property tests | Hypothesis | fast-check | `testing/quick`, rapid |
| Contract tests | real SDK + `httpx` mock transport | real SDK + MSW / nock | real SDK + `httptest.Server` |
| Mutation | mutmut | Stryker | go-mutesting / gremlins |
| Types | mypy | `tsc --noEmit` | compiler |
| Lint + security | ruff (`S` rules) | ESLint + eslint-plugin-security | golangci-lint + gosec |
| Format | ruff format | Prettier | gofmt |
| Dependency audit | pip-audit | `npm audit` / `pnpm audit` | govulncheck |
| Random order | pytest-randomly | Vitest `--sequence.shuffle` | `go test -shuffle=on` |
| Timeout | pytest-timeout | `testTimeout` | `-timeout` |
| Progress for slow tests | `Heartbeat` hooks in conftest (dots with `-v`) | built in: Vitest's default reporter shows running tests | built in: `go test -v` prints `=== RUN` as each test starts |
| Coverage (branches) | coverage.py `branch = true` | v8/istanbul branches threshold | `-covermode=atomic` (statements) |
| E2E + accessibility | Playwright (Python) + axe-playwright-python | Playwright + @axe-core/playwright | Playwright (any) |
| SAST | Semgrep | Semgrep | Semgrep |

`check.sh`, `e2e.sh` and `mutation.sh` keep the same shape and summary in
every language; only the commands inside change. In a mixed project, one
`check.sh` runs both packs' steps and prints one summary.

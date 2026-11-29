# Auditing a test suite

Use this when asked "what test standards are we missing?" or when taking
over a project. Check each item, then report the gaps ranked by value for
**this** project (a local tool and a public service rank differently), and
say which to add now and which can wait.

| # | Standard | How to check | Typical payoff |
|---|---|---|---|
| 1 | Levels labelled (unit/integration/e2e) | registered labels, strict mode, per-label summary | run fast subsets; know what CI covers |
| 2 | One check script = CI | CI calls the script, not its own commands | "passes locally" means passes in CI |
| 3 | Branch coverage with a floor | coverage config has branch mode and a fail-under | catches untested halves of conditions |
| 4 | Random order | shuffle plugin or runner option on by default | finds tests that depend on leftovers |
| 5 | Per-test timeout | default timeout set; long tests set their own | hung subprocess can't stall CI |
| 6 | Type checking | type checker in the check script | `None` and shape bugs before runtime |
| 7 | All supported language versions in CI | CI matrix matches the declared support range | version-specific breakage |
| 8 | Security tests labelled per defence | each documented defence has a failing-if-removed test | defences can't silently disappear |
| 9 | Property tests for untrusted-input parsers | each validator/filter has a rule test | filter bypasses, crashes on malformed input |
| 10 | Contract tests for external SDKs | real SDK over mock transport, strict validation | SDK/API drift that mocks hide |
| 11 | E2E of the main flow, by hand | a browser test of the real UI, excluded from CI | UI wiring, CSP, layout |
| 12 | Accessibility (WCAG AA) | axe on every view | contrast and labelling issues |
| 13 | Mutation testing of critical modules | tool configured, CI minimum | checks that could break unnoticed |
| 14 | No real keys or cost in default runs | grep tests for keys; real tests skip without them | safe CI, no surprise bills |
| 15 | Docs match the suite | testing doc counts and commands current | newcomers can run the right group |

Usually **not** worth it for a local single-user tool: load testing,
cross-browser E2E, visual regression. Revisit when the app is deployed or
has more users.

Before recommending a tool, check it supports the project's language
version and passes the dependency audit.

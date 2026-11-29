# E2E and accessibility tests

## E2E tests

The real app (all middleware, the real page) on a free `127.0.0.1` port
in a background thread, driven by Playwright in headless Chrome (installed
Chrome first, Playwright's Chromium as fallback; skip if neither). They
live in their own folder, carry the `e2e` label, and are **excluded by
default**, so the check script and CI never run them.

### Free and paid E2E tests

- **Scripted:** the expensive dependency (an LLM, a payment API) is
  replaced in the running app (dependency override) by a scripted fake.
  No key, no cost.
- **Real:** use the user's own provider and key. They take a fixture that
  skips the test when the provider or key is missing, use the smallest
  realistic input (a one-page example document), and record cost and
  tokens without asserting on them. Remote lookups they don't need to
  test (e.g. a search server) are faked to return the same small input.

### `scripts/e2e.sh`

Runs the E2E tests by hand. It checks the environment for each required
setting (provider, its key, model), reports each one found (a key only as
"found", never shown), asks for each one missing (keys with hidden
input), and exits without running anything if a required one is not
given. A typed key goes only into that test run's environment, never to a
file. It suggests the cheapest suitable model. After the run it prints a
summary from a JSON report the tests write: each test's result, scripted
or real, time; for real ones the provider, model, tokens, cost and
output size; totals. Extra arguments go to the test runner.

### Writing them

- Probe for Content-Security-Policy violations with an init script that
  records `securitypolicyviolation` events; require none.
- Fail on page JavaScript errors (`pageerror`).
- Wait with locator assertions (`expect(locator).to_be_visible()`), not
  sleeps, and not `wait_for_function` when the CSP forbids `eval`.
- Check layout rules the design promises (e.g. "no page scroll at
  1440×900": `scrollHeight <= innerHeight`).
- Each test starts from a clean server state: reset in-process lists and
  caches in the server fixture, or tests will see each other's data
  depending on order.
- Give real-model tests a long timeout, a bit longer than the in-test wait,
  so the clearer wait message fails first.

## Accessibility tests

Run axe-core (Python: `axe-playwright-python`; JS: `@axe-core/playwright`)
on every view: every tab, before and after the main action, so empty
states and filled lists are both checked. Restrict to WCAG tags
`wcag2a wcag2aa wcag21a wcag21aa wcag22aa`. Inject axe through
`page.evaluate` (DevTools), which the page's CSP does not block, so there
is no need to weaken the CSP. Report each violation as rule, impact, help
text and the first few targets, per view.

The usual first find is colour contrast (secondary text below 4.5:1 on a
tinted panel, status colours below it as text). Fix it in the design
tokens, not per element, and record the contrast rule in the project's UI
guidelines. Label the tests `accessibility` (and `e2e`).

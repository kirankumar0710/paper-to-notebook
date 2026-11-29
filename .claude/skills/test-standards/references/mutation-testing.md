# Mutation testing

Coverage shows a line ran, not that any test would fail if it were wrong.
A mutation tool makes many small changes to the code (`>` to `>=`, `in`
to `not in`, `and` to `or`, a string emptied, a slice index shifted) and
runs the tests that cover each one. A change no test notices is a
**survivor**. Tools: mutmut (Python), Stryker (JS/TS).

## Scope

Mutate only the modules where a silent break is costly, usually the
security defences and core rules, not the whole codebase. That keeps runs
around a minute and the survivors meaningful. The list is project config
(e.g. `[tool.mutmut] only_mutate` in `pyproject.toml`); record in the
project's `CLAUDE.md` that changing those modules means rerunning it.

## Running

`scripts/mutation.sh` (template in the language pack) runs the tool, prints the
score (caught ÷ (caught + survived); timeouts count as caught) and the
survivors grouped by function, writes a table to the CI summary page,
and with `--min N` fails below N%. Results are cached in a git-ignored
folder, so a rerun only retests what changed. In CI it is its own job
after the checks pass.

Set the minimum a few points below the first measured score. Its job is
to catch new code in those modules arriving without tests, not to chase
100%.

## Reading survivors

Look at the diff of each survivor (`mutmut show NAME`). Most fall in two
groups:

- **Equivalent or harmless:** message wording, log text, a header name in
  another case when lookups are case-insensitive, `"" → "XXXX"` defaults
  that are refused either way. Leave them.
- **Inside a check:** an allow-list pattern that could widen
  (`pattern[1:]` → `pattern[2:]` lets `evilexample.com` match
  `*.example.com`), a predicate that could invert (`in` → `not in`) with
  no test failing, a branch no test reaches with distinguishing input.
  Each is a missing test: add an example that pins the behaviour, with a
  comment that mutation testing found it, and rerun to see it caught.

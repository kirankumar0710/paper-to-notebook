#!/usr/bin/env bash
# Mutation testing: how well the tests check the security defences.
#
#   scripts/mutation.sh              run, then print the score and survivors
#   scripts/mutation.sh --min 75     also fail if the score is below 75%
#
# mutmut changes the code in small ways (">" to ">=", "in" to "not in",
# a string emptied) and runs the tests that cover it against each change.
# A change that no test notices is a "survivor". Many survivors are
# harmless (e.g. an error message's wording), but one inside a check
# (host, origin, path, package filter) means that check could break
# without a test failing. The modules mutated are listed in
# pyproject.toml ([tool.mutmut]); results stay in mutants/ (git-ignored),
# so a second run only retests what changed.
#
# CI runs it as the "mutation" job with --min (see ci.yml). Requires uv.

set -uo pipefail
# Run from the repo root (this script lives in scripts/).
cd "$(dirname "$0")/.."

min=""
if [[ "${1:-}" == "--min" ]]; then
    min="${2:?--min needs a percentage, e.g. --min 75}"
fi

uv sync --extra dev -q || exit 1

echo "==> Mutation testing (mutmut)"
# Progress is a spinner on one line; keep only the final counts.
uv run mutmut run 2>&1 | tr '\r' '\n' | grep -v '^\s*$' | tail -3
uv run mutmut export-cicd-stats >/dev/null || exit 1

survivors="$(uv run mutmut results 2>/dev/null | grep -E ': survived$' \
    | sed -E 's/^ *//; s/: survived$//')"

uv run python - "$min" "$survivors" <<'EOF'
import json
import os
import sys
from collections import Counter

minimum = float(sys.argv[1]) if sys.argv[1] else None
survivors = [s for s in sys.argv[2].splitlines() if s]
with open("mutants/mutmut-cicd-stats.json", encoding="utf-8") as file:
    stats = json.load(file)
# Timeouts count as caught: the change made the code hang, and the test
# run noticed.
caught = stats["killed"] + stats["timeout"]
tested = caught + stats["survived"]
score = 100 * caught / tested if tested else 100.0

print()
print(f"Mutants: {stats['total']}, caught {caught}, survived "
      f"{stats['survived']}, no tests {stats['no_tests']}")
print(f"Mutation score: {score:.1f}%"
      + (f" (minimum {minimum:g}%)" if minimum is not None else ""))

# Survivors by function: "sources.arxiv.x__lookup__mutmut_12" -> the
# function "sources.arxiv._lookup".
by_function = Counter(
    name.rsplit("__mutmut_", 1)[0]
    .replace(".xǁ", ".", 1)  # a method: "module.xǁClassǁmethod"
    .replace(".x_", ".", 1)  # a function: "module.x_function"
    .replace("ǁ", ".")
    for name in survivors
)
if by_function:
    print("\nSurvivors by function (see one: uv run mutmut show NAME):")
    for function, count in by_function.most_common():
        print(f"  {count:4}  {function}")

summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary:
    with open(summary, "a", encoding="utf-8") as out:
        out.write(
            f"### Mutation testing\n\nScore **{score:.1f}%** "
            f"({caught} of {tested} mutants caught"
            + (f", minimum {minimum:g}%" if minimum is not None else "")
            + ")\n\n| Survivors | Function |\n|---|---|\n"
            + "".join(f"| {c} | `{f}` |\n" for f, c in by_function.most_common())
        )

if minimum is not None and score < minimum:
    print(f"\nFAILED: mutation score {score:.1f}% is below {minimum:g}%.")
    sys.exit(1)
EOF

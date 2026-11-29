#!/usr/bin/env bash
# End-to-end tests: the real UI in headless Chrome. Run by hand only;
# scripts/check.sh and CI leave them out.
#
#   scripts/e2e.sh            settings from the environment, asking for any
#                       that is not set
#   scripts/e2e.sh -k login   extra arguments go to pytest
#
# Adapt REQUIRED and SECRETS to the project. Each variable found is
# reported (a secret only as "found", never shown); each one missing is
# asked for (secrets without echo). If a required one is not given, it
# exits without running anything. A typed secret is passed only to this
# test run, through its environment, and never written to a file.

set -uo pipefail
# Run from the repo root (this script lives in scripts/).
cd "$(dirname "$0")/.."

# Variables the real E2E tests need, and which of them are secret.
REQUIRED=(PROVIDER PROVIDER_API_KEY)
SECRETS=(PROVIDER_API_KEY)

is_secret() {
  local name
  for name in "${SECRETS[@]}"; do [[ "$name" == "$1" ]] && return 0; done
  return 1
}

for var in "${REQUIRED[@]}"; do
  if [[ -n "${!var:-}" ]]; then
    if is_secret "$var"; then
      echo "$var: found"
    else
      echo "$var: ${!var} (found)"
    fi
    continue
  fi
  echo "$var is not set."
  if is_secret "$var"; then
    read -r -s -p "$var (hidden): " value
    echo
  else
    read -r -p "$var: " value
  fi
  if [[ -z "$value" ]]; then
    echo "No $var given; exiting, nothing run." >&2
    exit 2
  fi
  export "$var=$value"
  unset value
done

# The tests write their results here; print a summary from it after the
# run (see tests/conftest.py, run_report), e.g. with a small script.
report="$(mktemp)"
trap 'rm -f "$report"' EXIT
TEST_REPORT_JSON="$report" uv run pytest -m e2e -v -p no:logging "$@"
exit $?

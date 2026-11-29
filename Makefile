# Short aliases for the scripts in scripts/; each one just runs the
# script, so `make check` and `scripts/check.sh` do exactly the same.
# Pass extra arguments with ARGS, e.g.  make e2e ARGS="-k arxiv"

.DEFAULT_GOAL := help
.PHONY: help run check fix test unit e2e mutation

help: ## List the targets
	@grep -E '^[a-z0-9]+:.*## ' $(MAKEFILE_LIST) \
		| awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

run: ## Start the server and dashboard (python3 run.py)
	python3 run.py

check: ## Every check CI runs, with a summary (scripts/check.sh)
	scripts/check.sh

fix: ## Auto-fix lint and formatting, then check (scripts/check.sh --fix)
	scripts/check.sh --fix

test: ## All tests except E2E, with coverage
	uv run pytest --cov $(ARGS)

unit: ## Unit tests only (fast)
	uv run pytest -m unit $(ARGS)

e2e: ## Browser tests, by hand; asks for provider and key (scripts/e2e.sh)
	scripts/e2e.sh $(ARGS)

mutation: ## Mutation testing of the security code (scripts/mutation.sh)
	scripts/mutation.sh $(ARGS)

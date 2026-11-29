"""Count tests per file and per marker, without running them.

A pytest plugin: collects every test (E2E included) and prints a table of
files by marker, plus totals; with $COUNT_OUT set, also writes the counts
as JSON (e.g. to build a testing doc). Use it for audits and to keep docs
in step with the suite:

    PYTHONPATH=<this folder> uv run pytest -p marker_counts --co -q -m "" \\
        -p no:randomly

Edit MARKERS to match the project's registered markers.
"""

import json
import os
from collections import defaultdict

MARKERS = (
    "unit",
    "integration",
    "e2e",
    "security",
    "property",
    "contract",
    "accessibility",
)


def pytest_collection_finish(session):
    counts = defaultdict(lambda: dict.fromkeys(MARKERS, 0))
    for item in session.items:
        path = item.nodeid.split("::")[0].removeprefix("tests/")
        names = {mark.name for mark in item.iter_markers()}
        for marker in MARKERS:
            counts[path][marker] += marker in names

    width = max([len(p) for p in counts] + [5])
    header = "".join(f"{m[:5]:>7}" for m in MARKERS)
    lines = [f"{'file':<{width}}{header}"]
    for path in sorted(counts):
        row = "".join(f"{counts[path][m]:>7}" for m in MARKERS)
        lines.append(f"{path:<{width}}{row}")
    totals = "".join(
        f"{sum(c[m] for c in counts.values()):>7}" for m in MARKERS
    )
    lines.append(f"{'total':<{width}}{totals}")
    session.config.get_terminal_writer().line("\n" + "\n".join(lines))

    out = os.environ.get("COUNT_OUT")
    if out:
        with open(out, "w", encoding="utf-8") as file:
            json.dump(counts, file, indent=1)

"""Check one completed privacy query result. Print only a bounded status, never input data."""

import argparse
import json
from pathlib import Path
from typing import Literal

type Status = Literal["passed", "failed", "unverified"]
TABLES = {
    "AppRequests",
    "AppDependencies",
    "AppTraces",
    "AppEvents",
    "AppExceptions",
    "AppGenAIContent",
}


def trace_status(rows: object) -> Status:
    if not isinstance(rows, list):
        return "unverified"
    seen: set[str] = set()
    correlated_request = False
    suspicious = False
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "Table",
            "Rows",
            "Correlated",
            "MarkerRows",
            "PayloadRows",
        }:
            return "unverified"
        table = row["Table"]
        if not isinstance(table, str) or table not in TABLES or table in seen:
            return "unverified"
        total, correlated, markers, payloads = (
            row["Rows"],
            row["Correlated"],
            row["MarkerRows"],
            row["PayloadRows"],
        )
        if any(
            type(value) is not int or value < 0 for value in (total, correlated, markers, payloads)
        ):
            return "unverified"
        if max(correlated, markers, payloads) > total:
            return "unverified"
        seen.add(table)
        suspicious |= bool(markers or payloads) or (table == "AppGenAIContent" and total > 0)
        correlated_request |= table == "AppRequests" and correlated > 0
    if suspicious:
        return "failed"
    if "AppGenAIContent" not in seen or not correlated_request:
        return "unverified"
    return "passed"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("counts", type=Path, help="Private JSON array of count rows")
    args = parser.parse_args()
    try:
        status = trace_status(json.loads(args.counts.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError):
        parser.exit(2, "unverified: could not read the aggregated query result\n")
    print(status)
    if status != "passed":
        raise SystemExit(1 if status == "failed" else 2)


if __name__ == "__main__":
    main()

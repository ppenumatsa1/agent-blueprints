"""Check a private transaction query export against a predeclared synthetic invocation."""

import argparse
import json
import re
from pathlib import Path


def correlate(
    rows,
    trace_id,
    api_span,
    responses_span,
    case_id,
    tool,
    tool_outcome,
    effect_outcome,
):
    if not re.fullmatch(r"[a-f0-9]{32}", trace_id) or trace_id == "0" * 32:
        raise ValueError("Expected a valid W3C trace ID.")
    if not api_span or not responses_span or api_span == responses_span or not case_id:
        raise ValueError(
            "Expected distinct API and Responses span IDs and an opaque case ID."
        )
    spans = {}
    for row in rows:
        span_id = row["Id"]
        if not span_id or row["OperationId"] != trace_id or span_id in spans:
            raise ValueError(
                "Unexpected trace or duplicate/missing span ID in query export."
            )
        spans[span_id] = row

    def descends(child, ancestor):
        visited = set()
        while child in spans:
            if child in visited:
                raise ValueError("Cycle in recorded span parentage.")
            visited.add(child)
            child = spans[child]["ParentId"]
            if child == ancestor:
                return True
        return False

    def stage(name, parent_ids):
        matches = [
            row
            for row in rows
            if row["Name"] == f"order_resolution.{name}" and row["caseId"] == case_id
        ]
        chained = [
            row
            for row in matches
            if any(descends(row["Id"], parent) for parent in parent_ids)
        ]
        return matches, chained

    api = spans.get(api_span)
    responses = spans.get(responses_span)
    api_status = (
        "unverified"
        if not api
        else "passed"
        if api["tableName"] == "AppRequests"
        else "failed"
    )
    response_status = (
        "unverified"
        if not api or not responses
        else "passed"
        if descends(responses_span, api_span)
        else "failed"
    )
    graphs, chained_graphs = stage(
        "graph", [responses_span] if response_status == "passed" else []
    )
    graph_ids = [row["Id"] for row in chained_graphs]
    checks = {
        "api": api_status,
        "responses_parentage": response_status,
        "graph_parentage": "unverified"
        if not graphs
        else "passed"
        if chained_graphs
        else "failed",
    }
    if tool is not None:
        tool_rows, _ = stage("tool", graph_ids)
        tool_rows = [row for row in tool_rows if row["toolName"] == tool]
        checks["tool_outcome"] = (
            "unverified"
            if not tool_rows
            else "passed"
            if all(
                row["toolOutcome"] == tool_outcome
                and any(descends(row["Id"], graph) for graph in graph_ids)
                for row in tool_rows
            )
            else "failed"
        )
    if effect_outcome is not None:
        effects, chained_effects = stage("effect", graph_ids)
        checks["effect_outcome"] = (
            "unverified"
            if not effects
            else "passed"
            if len(effects) == len(chained_effects)
            and all(row["effectOutcome"] == effect_outcome for row in effects)
            else "failed"
        )
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, required=True, help="Query result JSON array."
    )
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--api-span", required=True)
    parser.add_argument("--responses-span", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--tool")
    parser.add_argument("--tool-outcome", choices=("allowed", "denied", "failed"))
    parser.add_argument(
        "--effect-outcome", choices=("applied", "not_applied", "failed", "unknown")
    )
    args = parser.parse_args()
    if bool(args.tool) != bool(args.tool_outcome):
        parser.error("--tool and --tool-outcome must be provided together.")
    checks = correlate(
        json.loads(args.input.read_text(encoding="utf-8")),
        args.trace_id,
        args.api_span,
        args.responses_span,
        args.case_id,
        args.tool,
        args.tool_outcome,
        args.effect_outcome,
    )
    print(json.dumps(checks, indent=2))
    return int(any(status != "passed" for status in checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())

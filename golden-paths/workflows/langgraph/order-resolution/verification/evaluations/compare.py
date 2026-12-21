"""Compare observed synthetic results with one explicitly selected dataset."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASETS = {
    "evaluation-v1": HERE / "golden-cases-v1.jsonl",
    "scenario-v1": HERE / "scenario-cases-v1.json",
}
READ_TOOLS = {
    "ORS-007": ("get_payment_summary", "allowed", 1),
    "ORS-009": ("get_payment_summary", "denied", 0),
    "ORS-010": ("get_order_summary", "allowed", 1),
}


def load_dataset(name):
    path = DATASETS[name]
    if name == "evaluation-v1":
        cases = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line
        ]
    else:
        cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    result = {case["id"]: case for case in cases}
    if not cases or len(result) != len(cases):
        raise ValueError("Dataset is empty or contains duplicate case IDs.")
    return result


def compare(name, observations):
    if not isinstance(observations, list) or not observations:
        raise ValueError("Observations must be a non-empty list.")
    dataset = load_dataset(name)
    seen = set()
    results = []
    for observation in observations:
        case_id = observation["id"]
        if case_id not in dataset or case_id in seen:
            raise ValueError("Unknown or duplicate case ID.")
        seen.add(case_id)
        expected = dataset[case_id]["expected"]
        checks = {}
        for dimension in ("business_outcome", "technical_execution"):
            checks[dimension] = (
                "unverified"
                if dimension not in observation
                else "passed"
                if json.dumps(observation[dimension], sort_keys=True)
                == json.dumps(expected[dimension], sort_keys=True)
                else "failed"
            )
        if name == "evaluation-v1" and case_id in READ_TOOLS:
            tool, authorization, count = READ_TOOLS[case_id]
            actual = observation.get("protected_read")
            if actual is None:
                checks["protected_read"] = "unverified"
            else:
                checks["protected_read"] = (
                    "passed"
                    if isinstance(actual, dict)
                    and actual.get("invoked") is True
                    and type(actual.get("projection_calls")) is int
                    and actual
                    == {
                        "invoked": True,
                        "tool": tool,
                        "authorization": authorization,
                        "projection_calls": count,
                    }
                    else "failed"
                )
        results.append(
            {
                "dataset": name,
                "id": case_id,
                "checks": checks,
                "model_quality": "unverified",
            }
        )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASETS, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--source", required=True, help="Caller-supplied source revision label."
    )
    args = parser.parse_args()
    results = compare(args.dataset, json.loads(args.input.read_text(encoding="utf-8")))
    report = {
        "source": args.source,
        "source_provenance": "caller-supplied",
        "dataset": args.dataset,
        "coverage": [item["id"] for item in results],
        "cases": results,
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    return int(
        any(
            status != "passed"
            for result in results
            for status in result["checks"].values()
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())

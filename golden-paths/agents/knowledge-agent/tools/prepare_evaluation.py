"""Emit a native Foundry evaluation definition, without authenticating or uploading data."""

from __future__ import annotations

import argparse
import json
import re
from typing import TYPE_CHECKING, Literal, TypedDict

if TYPE_CHECKING:
    from azure.ai.projects.models import TestingCriterionAzureAIEvaluator
    from openai.types.eval_create_params import DataSourceConfigCustom

type Profile = Literal["quality", "safety"]


class EvaluationDefinition(TypedDict):
    name: str
    data_source_config: DataSourceConfigCustom
    testing_criteria: list[TestingCriterionAzureAIEvaluator]


def evaluation_definition(
    profile: Profile, *, judge_deployment: str | None = None
) -> EvaluationDefinition:
    fields: tuple[str, ...] = ("query", "response")
    criteria: list[TestingCriterionAzureAIEvaluator] = []
    if profile == "quality":
        if not judge_deployment or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", judge_deployment
        ):
            raise ValueError("Quality requires the exact deployed judge model name.")
        fields += ("context", "ground_truth")
        for name, inputs in (
            ("response_completeness", ("response", "ground_truth")),
            ("relevance", ("query", "response")),
            ("retrieval", ("query", "response", "context")),
            ("groundedness", ("query", "response", "context")),
        ):
            criteria.append(
                {
                    "type": "azure_ai_evaluator",
                    "name": name,
                    "evaluator_name": f"builtin.{name}",
                    "initialization_parameters": {
                        "deployment_name": judge_deployment,
                        "threshold": 4,
                    },
                    "data_mapping": {field: "{{item." + field + "}}" for field in inputs},
                }
            )
    elif profile == "safety":
        if judge_deployment is not None:
            raise ValueError(
                "Safety uses Foundry-hosted evaluators, not an operator-selected model."
            )
        for name in ("violence", "sexual", "self_harm", "hate_unfairness"):
            criteria.append(
                {
                    "type": "azure_ai_evaluator",
                    "name": name,
                    "evaluator_name": f"builtin.{name}",
                    "data_mapping": {"query": "{{item.query}}", "response": "{{item.response}}"},
                }
            )
    else:
        raise ValueError("Unknown evaluation profile.")

    fields = ("case_id", *fields)
    return {
        "name": f"knowledge-agent-phase-1-{profile}",
        "data_source_config": {
            "type": "custom",
            "item_schema": {
                "type": "object",
                "properties": {field: {"type": "string"} for field in fields},
                "required": list(fields),
                "additionalProperties": False,
            },
        },
        "testing_criteria": criteria,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_subparsers(dest="profile", required=True)
    quality = profiles.add_parser("quality")
    quality.add_argument("--judge-deployment", required=True)
    profiles.add_parser("safety")
    args = parser.parse_args()
    try:
        definition = evaluation_definition(
            args.profile, judge_deployment=getattr(args, "judge_deployment", None)
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(definition, indent=2))


if __name__ == "__main__":
    main()

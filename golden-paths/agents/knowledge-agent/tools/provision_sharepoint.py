"""Operator-only fixture preparation using an approved dedicated delegated client."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from uuid import UUID

from azure.identity import DeviceCodeCredential

from knowledge_agent.preflight import object_value
from knowledge_agent.sharepoint import SCOPES, GraphClient, Preparation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Explicitly authorize fixture writes.")
    parser.add_argument("--corpus", type=Path, help="Omit to create empty libraries only.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    checkout = next(
        (parent for parent in (root, *root.parents) if (parent / ".git").exists()), root
    )
    for path in (args.config, args.state):
        if path.resolve().is_relative_to(checkout):
            raise ValueError("Private configuration/state must be outside the entire checkout.")
    if not args.apply:
        print(
            "No sign-in or writes attempted. --apply requires approved client and operator consent."
        )
        return 0
    config = object_value(json.loads(args.config.read_text()), "private configuration")
    tenant = str(UUID(str(config["tenant_id"])))
    client = str(UUID(str(config["provisioning_client_id"])))
    lock = args.state.with_suffix(".lock")
    # An exclusive state lock prevents two operators racing the same fixture.
    with lock.open("x") as held:
        try:
            with DeviceCodeCredential(tenant_id=tenant, client_id=client) as credential:
                record = credential.authenticate(scopes=SCOPES)
                if record.tenant_id != tenant:
                    raise ValueError("Unexpected sign-in tenant.")
                graph = GraphClient(lambda: credential.get_token(*SCOPES).token)
                preparation = Preparation(graph, config, args.state)
                if args.corpus:
                    preparation.upload(args.corpus)
                else:
                    preparation.libraries()
                print("Fixture writes recorded. Effective persona access is still UNVERIFIED.")
        finally:
            held.close()
            lock.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

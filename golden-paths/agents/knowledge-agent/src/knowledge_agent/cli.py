"""Only read-only preflight is exposed while required compatibility is unresolved."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from azure.core.exceptions import ClientAuthenticationError
from azure.identity import AzureCliCredential, CredentialUnavailableError

from knowledge_agent.preflight import AzureReader, Config, object_value, report, run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="External private JSON config.")
    args = parser.parse_args()
    try:
        config = Config.parse(object_value(json.loads(args.config.read_text()), "configuration"))
        with AzureCliCredential(tenant_id=config.tenant_id, process_timeout=30) as credential:
            reader = AzureReader(lambda scope: credential.get_token(scope).token)
            checks = run(config, reader)
        print(json.dumps(report(checks), indent=2))
        return 2 if any(check.status != "passed" for check in checks) else 0
    except (ValueError, OSError):
        print(
            "Invalid or unreadable private configuration. No mutation attempted.", file=sys.stderr
        )
        return 2
    except (ClientAuthenticationError, CredentialUnavailableError):
        print(
            "Explicit-tenant CLI credential unavailable. Sign-in requires the operator; "
            "no default change, alternate credential or login attempted.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

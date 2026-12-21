# Factory verification

From this directory, use an isolated Python 3.12 environment:

```powershell
python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = (Resolve-Path ..).Path
python -m unittest discover -s tests -v
```

Run this suite for Factory contract and tooling changes. Contract fixtures are
synthetic and do not attest to deployed behavior. Formal
[readiness validation](../docs/readiness-validator.md) applies only when the
selected policy, plan, or applicable contract requires it.

With the same environment active, from the repository root:

```text
python -m ruff check factory/scripts factory/verification
python -m ruff format --check factory/scripts factory/verification
python -m mypy --config-file factory/verification/mypy.ini factory/verification/readiness/release.py factory/verification/scripts
```

The existing `contracts` job also reports mypy diagnostics for the remaining
Factory verification code and tests. The Factory verification owner should
address that legacy debt before making the full-scope step enforcing. The
diagnostic job step runs real type analysis and can report failures; it is not
a pass or a formal readiness assessment.

Application tests, fixtures, and evaluations live with their Golden Path.
Golden Path cases that call a protected API as the signed-in operator follow the
[delegated API test authentication standard](../standards/delegated-api-test-authentication.md).

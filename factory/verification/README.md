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

Application tests, fixtures, and evaluations live with their Golden Path.

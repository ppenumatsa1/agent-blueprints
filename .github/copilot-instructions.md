# Copilot instructions

- Follow [AGENTS.md](../AGENTS.md) for the contributor workflow and
  [engineering standards](../docs/engineering-standards.md) for safeguards.
  Task plans select applicable procedures; they do not override requirements.
- This is a public repository: never commit credentials, secrets, customer
  data, tenant or subscription IDs, tenant-specific configuration, private
  evidence, or copied scenario-specific code. Use synthetic fixtures for
  shared examples and CI.
- Keep blueprints framework-native and independently deployable. Do not add a
  shared runtime dependency or conflate conversation, framework checkpoints,
  business state, and human approval.
- Protected public endpoints still require authentication and authorization.
  Keep model/tool input untrusted, side effects idempotent, and logs
  privacy-safe. Never silently replace failed model calls with synthetic output.
- Cloud resource creation, deployment, migration, identity or RBAC changes,
  and live submissions require explicit, scoped authorization. Reuse an
  existing authorization while its recorded target, operations, conditions,
  and limits cover the work; obtain additional authorization for uncovered
  work or when the existing authorization requires it. A plan or gate neither
  authorizes an operation nor waives an unmet safeguard.
- Map significant requirements to checks and evidence; label assumptions and
  unverified claims. Do not weaken, skip, or relabel failed or unverified
  checks. Follow the [readiness contract](../docs/readiness-contract.md):
  prototype may disclose non-blocking failures; production requires verified,
  scoped and independently reviewed human risk acceptance for non-blocking
  failures or unknowns. Critical and security-critical checks cannot be
  silently downgraded or waived.
- For development POCs, prioritize the smallest authorized end-to-end synthetic
  cycle on the current CI-validated candidate; defer non-blocking refinements
  until it is observed. Do not turn retrospective unknowns or aspirational
  checks into rollout gates unless needed to prevent an immediate safety,
  security, or data-integrity risk. Preserve existing explicit safeguards.
- Keep contract versions and synthetic examples consistent. Schemas do not
  authenticate people, verify artifacts, or enforce cross-file traceability;
  schema validation is not a release gate. Future producer metadata belongs
  under `extensions` and cannot override required contract semantics.
- Run `python -m unittest discover -s tests -v` after contract changes, in an
  isolated environment with `requirements-dev.txt` installed. CI must remain
  usable on GitHub-hosted runners without Azure credentials.

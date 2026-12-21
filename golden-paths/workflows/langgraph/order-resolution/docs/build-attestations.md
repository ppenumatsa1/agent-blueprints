# Build and source provenance

The checked-in locks, Dockerfiles and CI image build define build inputs and
checks; they do not by themselves prove source-to-image binding or what is
running. This reference adds no attestation gate or deployment authorization.

## What the repository establishes

- `backend/uv.lock`, `business-service/uv.lock`, and the hosted Linux
  `hosted-agent/requirements-linux.txt` pin dependency resolutions; the
  hosted lock contains package hashes.
- The frontend workspace uses the checked-in
  [`package-lock.json`](../package-lock.json). The Studio's
  [`frontend/Dockerfile`](../frontend/Dockerfile) Node/Nginx base references
  are tags rather than immutable image digests.
- The hosted image uses a digest-pinned base in
  [`hosted-agent/Dockerfile`](../hosted-agent/Dockerfile). The API image's
  [`backend/Dockerfile`](../backend/Dockerfile) uses the `python:3.12-slim`
  tag, so the base is not fixed to an OCI digest there.
- The `langgraph-hosted` CI job builds the hosted image and checks its
  configured UID. It does not publish an image digest or validate an
  attestation. The `langgraph-compose` job builds and smokes an independent
  API-only copy; it does not run the LangGraph workflow.
- The [application release runbook](../deployment/applications.md) requires
  separately verified source/image evidence and ACR digest readback before
  an authorized deployment. A tag, local image ID, or successful build is
  not the deployed manifest digest.

## Evidence boundary

A dependency hash constrains package bytes, and a digest-pinned base constrains
one build input. Neither binds the reviewed source revision to the build
context, arguments, resulting image and independently observed deployment.
The project has no LangGraph-specific verifier that validates those links.
The MAF optional attestation preflight is not a LangGraph image verifier and
must not be cited as one.

The Factory's general
[release-evidence builder](../../../../../factory/verification/scripts/build_release_evidence.py)
and [readiness validator](../../../../../factory/verification/readiness/release.py)
can hash and validate selected evidence artifacts against a manifest. They
do not inspect an OCI build or independently bind source to an image. Apply
those contracts only when selected for the work; they do not fill the
project's source-to-image gap.

If a selected contract later requires stronger provenance, use a separately
reviewed, independently governed process that verifies the source revision,
checkout, build context and arguments, base/dependencies, image digest,
attestation signer and identity, registry readback, and serving revision.
Report missing evidence as unverified. Do not add a gate merely because an
attestation tool or historical MAF procedure exists.

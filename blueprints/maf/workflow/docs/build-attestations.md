# Optional build-attestation preflight

`scripts/verify_build_attestations.py` checks attestations for three pinned
OCI image digests. It is an optional online evidence check, not a gate for
every POC build. It does not deploy, authorize release, or prove which image
is running.

The policy pins the source repository and revision, GitHub IDs, each image
digest, and the signer workflow identity and revision. Supply an absolute
policy path outside the project. An external path alone does not prove who
controls the policy. Keep credentials and private deployment details out of
the repository and logs.

Use Python 3.12 and GitHub CLI 2.97.0 or later within major version 2. The
operator needs approved access to GitHub attestations and each registry. The
script uses GitHub's online trust configuration; GitHub Enterprise Server and
offline verification are not supported.

```text
python scripts/verify_build_attestations.py --policy <absolute-external-policy.json>
```

For each digest, the script runs `gh attestation verify` and checks the
configured issuer, signer, source revision/ref, runner, SLSA predicate,
repository and owner IDs, subject name and digest, timestamps, and standard
GitHub Actions build fields. It rejects missing, malformed, duplicate, or
ambiguous records. This can reject valid custom or multi-subject attestations.

Success reports `build_attestations: verified`, but leaves
`deployment_provenance: unverified` and `release_authorized: false`. Exit 0
is not release authorization. Output includes the source revision; protect it
according to the source's sensitivity.

## Evidence limits

- A certificate's event SHA may differ from the actual checkout. Verified
  source-to-image binding also needs a separately governed builder to bind
  the reviewed revision, checkout, build output, context, arguments, base
  images, and dependencies. A digest or builder-controlled signature alone
  does not prove this.
- Current local-context ACR builds and Foundry source ZIP `remote_build` do
  not establish that binding. A ZIP hash is not an image digest.
- Deployment provenance also needs an independently governed observer to
  authenticate fresh, scoped provider observations. This preflight does not
  inspect Azure, verify a signed observation, or prevent concurrent changes.
- The preflight does not provide isolation, protected environments, a target
  artifact, or a live deployment. Existing authorization and security
  controls still apply. If evidence is missing, report it as unverified.

These are conditions for the stronger evidence claims, not requirements for
every POC build. See GitHub's [attestation guidance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
and [reusable-workflow guidance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/increase-security-rating).

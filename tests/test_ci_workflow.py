import os
import shlex
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class VerificationWorkflowTests(unittest.TestCase):
    def test_existing_six_jobs_remain_and_browser_is_additive(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        original = (
            "contracts",
            "maf-infrastructure",
            "maf-core",
            "maf-frontend",
            "maf-compose",
            "maf-independent",
        )
        for job in original:
            self.assertEqual(workflow.count(f"  {job}:\n"), 1, job)
        self.assertEqual(workflow.count("  maf-browser:\n"), 1)
        self.assertIn("npm run e2e:local", workflow)
        self.assertIn("python scripts/instantiate_maf.py", workflow)
        self.assertIn('cd "$ORDER_RESOLUTION_DIR/hosted-agent"', workflow)
        self.assertIn("uv pip install --python", workflow)
        self.assertIn("python -m unittest discover -s tests -v", workflow)
        self.assertIn(
            "python -m unittest discover -s scripts/foundry/tests -v", workflow
        )
        self.assertIn(
            "docker build --platform linux/amd64 --tag agent-blueprints-hosted:ci",
            workflow,
        )
        order_resolution_backend = workflow.split(
            "      - name: Run generated Order Resolution API, workflow, database, and UI tests\n",
            1,
        )[1].split("      - name:", 1)[0]
        self.assertIn(
            "uv run --locked python -m unittest discover -s tests -v",
            order_resolution_backend,
        )

    def test_generated_evidence_is_produced_from_the_exact_source_head(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        independent = workflow.split("  maf-independent-shards:\n", 1)[1].split(
            "\n  maf-independent:\n", 1
        )[0]
        self.assertIn(
            "ref: ${{ github.event.pull_request.head.sha || github.sha }}",
            independent,
        )
        self.assertIn(
            'echo "SOURCE_REVISION=$(git rev-parse HEAD)" >> "$GITHUB_ENV"',
            independent,
        )
        self.assertIn(
            'test -z "$(git status --porcelain --untracked-files=no)"', independent
        )
        self.assertIn('python scripts/instantiate_maf.py "$destination"', independent)
        self.assertIn(
            'python scripts/instantiate_maf.py "$order_resolution" --profile order-resolution',
            independent,
        )

    def test_independent_shards_preserve_check_ownership_and_evidence(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        shards = workflow.split("  maf-independent-shards:\n", 1)[1].split(
            "\n  maf-independent:\n", 1
        )[0]
        self.assertIn("fail-fast: false", shards)
        self.assertIn(
            "kind: [default, profile, profile-hosted, hosted, compose-default, compose-profile]",
            shards,
        )
        assignments = {
            "Validate generated infrastructure without Azure credentials": "default",
            "Run generated backend and frontend tests": "default",
            "Run generated Business API and MCP checks": "profile",
            "Run generated contracts and golden acceptance without skips": "default",
            "Run real evidence producer and independent validator": "default",
            "Run generated Order Resolution API, workflow, database, and UI tests": "profile",
            "Run generated Order Resolution hosted tests": "profile-hosted",
            "Produce Order Resolution evaluation evidence and run independent validator": "profile",
            "Build and verify the generated hosted image without Azure": "hosted",
            "Build and verify generated Compose stack": "compose-default",
            "Build and verify generated Order Resolution Compose stack": "compose-profile",
        }
        for name, kind in assignments.items():
            with self.subTest(step=name):
                step = shards.split(f"      - name: {name}\n", 1)[1].split(
                    "      - name:", 1
                )[0]
                self.assertIn(f"if: matrix.kind == '{kind}'\n", step)
        for marker in (
            "verify_framework_supply_chain.py",
            "uv sync --locked --project",
            "npm ci --no-audit --no-fund",
            "maf-instance-test",
            "maf-generated-ci",
            "maf-order-resolution-ci",
            "docker compose -p maf-generated-ci down --volumes --remove-orphans",
            "docker compose -p maf-order-resolution-ci down --volumes --remove-orphans",
            "name: maf-generated-evidence-${{ matrix.kind }}",
            "name: maf-independent-completion-${{ matrix.kind }}",
        ):
            self.assertIn(marker, shards)

        aggregate = workflow.split("  maf-independent:\n", 1)[1].split(
            "\n  maf-browser:\n", 1
        )[0]
        self.assertIn("if: always()", aggregate)
        self.assertIn("needs: [maf-independent-shards]", aggregate)
        self.assertIn("name: maf-generated-evidence-default", aggregate)
        self.assertIn("name: maf-generated-evidence-profile", aggregate)
        self.assertIn("name: maf-generated-evidence\n", aggregate)
        self.assertIn("pattern: maf-independent-completion-*", aggregate)
        self.assertIn("merge-multiple: true", aggregate)
        self.assertIn("maf-generated/verification/evidence/run", aggregate)
        self.assertIn(
            "maf-order-resolution-generated/verification/evidence/order-resolution",
            aggregate,
        )

    def test_independent_aggregate_rejects_non_success_and_missing_evidence(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("Bash is required to exercise the GitHub Actions step.")
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        aggregate = workflow.split("  maf-independent:\n", 1)[1].split(
            "\n  maf-browser:\n", 1
        )[0]
        step = aggregate.split(
            "      - name: Require every independent shard to succeed\n", 1
        )[1]
        self.assertIn("if: always()", step)
        self.assertIn("${{ needs.maf-independent-shards.result }}", step)
        self.assertIn("${{ steps.default_evidence.outcome }}", step)
        self.assertIn("${{ steps.profile_evidence.outcome }}", step)
        self.assertIn("${{ steps.completions.outcome }}", step)
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        for shard, default, profile, completions, missing, expected in (
            ("success", "success", "success", "success", "", 0),
            ("failure", "success", "success", "success", "", 1),
            ("skipped", "success", "success", "success", "", 1),
            ("cancelled", "success", "success", "success", "", 1),
            ("", "success", "success", "success", "", 1),
            ("success", "failure", "success", "success", "", 1),
            ("success", "success", "skipped", "success", "", 1),
            ("success", "success", "success", "failure", "", 1),
            *(
                ("success", "success", "success", "success", kind, 1)
                for kind in (
                    "default",
                    "profile",
                    "profile-hosted",
                    "hosted",
                    "compose-default",
                    "compose-profile",
                )
            ),
        ):
            with self.subTest(
                shard=shard, default=default, profile=profile, missing=missing
            ):
                assignments = (
                    f"SHARD_RESULT={shlex.quote(shard)}\n"
                    f"DEFAULT_EVIDENCE={shlex.quote(default)}\n"
                    f"PROFILE_EVIDENCE={shlex.quote(profile)}\n"
                    f"COMPLETIONS={shlex.quote(completions)}\n"
                    f"MISSING={shlex.quote(missing)}\n"
                    "COMPLETION_DIR=/evidence\n"
                    'test() { [ "$1" = -f ] && [ "$2" != "$COMPLETION_DIR/$MISSING" ]; }\n'
                )
                result = subprocess.run(
                    [bash, "-e", "-s"],
                    input=(assignments + script).encode(),
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, expected, result.stderr.decode())

    def test_dependency_cache_does_not_replace_locked_installs_or_share_environments(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        shards = workflow.split("  maf-independent-shards:\n", 1)[1].split(
            "\n  maf-independent:\n", 1
        )[0]
        cache = shards.split(
            "      - name: Restore generated dependency downloads\n", 1
        )[1].split("      - name:", 1)[0]
        for path in ("~/.cache/uv", "~/.cache/pip", "~/.npm"):
            self.assertIn(path, cache)
        for manifest in (
            "blueprints/maf/workflow/backend/uv.lock",
            "blueprints/maf/workflow/frontend/package-lock.json",
            "profiles/order-resolution/backend/uv.lock",
            "profiles/order-resolution/hosted-agent/requirements.txt",
            "profiles/order-resolution/business-service/uv.lock",
        ):
            self.assertIn(manifest, cache)
        self.assertIn("${{ matrix.kind }}", cache)
        self.assertNotIn("restore-keys", cache)
        self.assertNotIn(".venv", cache)
        install = shards.split(
            "      - name: Install generated project test dependencies\n", 1
        )[1].split("      - name:", 1)[0]
        self.assertNotIn("cache-hit", install)
        self.assertIn('uv sync --locked --project "$project/backend"', install)
        self.assertIn("npm ci --no-audit --no-fund", install)
        profile = shards.split(
            "      - name: Run generated Order Resolution API, workflow, database, and UI tests\n",
            1,
        )[1].split("      - name:", 1)[0]
        hosted = shards.split(
            "      - name: Run generated Order Resolution hosted tests\n", 1
        )[1].split("      - name:", 1)[0]
        self.assertNotIn("uv pip install --python", profile)
        business = shards.split(
            "      - name: Run generated Business API and MCP checks\n", 1
        )[1].split("      - name:", 1)[0]
        self.assertIn(
            'uv pip install --python "$ORDER_RESOLUTION_DIR/backend/.venv/bin/python" '
            '--no-deps --reinstall "$RUNNER_TEMP/business-wheel/"*.whl',
            business,
        )
        self.assertIn("if: matrix.kind == 'profile-hosted'", hosted)
        self.assertIn('PYTHONPATH="$PWD/src:$ORDER_RESOLUTION_DIR/backend"', hosted)
        self.assertIn("-m unittest discover -s tests -v", hosted)

    def test_cloud_validation_is_manual_exact_revision_and_non_deploying(self):
        workflow = (ROOT / ".github" / "workflows" / "cloud-validation.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("pull_request:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertIn('test "$(git rev-parse HEAD)" = "$SOURCE_REVISION"', workflow)
        self.assertIn("verify_active_revision.py", workflow)
        self.assertIn("verify_app_insights_correlation.py", workflow)
        self.assertIn("--capture-foundry", workflow)
        self.assertIn("--foundry-evidence", workflow)
        self.assertIn("tests.hosted_failure_runner", workflow)
        self.assertIn("tests.test_order_resolution_real_provider", workflow)
        self.assertIn("npm run e2e:live", workflow)
        self.assertIn("python -m readiness.release", workflow)
        self.assertIn(
            "python -m pip install -r requirements-dev.txt",
            workflow,
        )
        self.assertIn(
            'assert report["dimensions"]["azure_runtime"]["status"] == "passed"',
            workflow,
        )
        self.assertEqual(workflow.count("id-token: write"), 2)
        self.assertIn("E2E_OWNER_SESSION_STORAGE_JSON", workflow)
        self.assertIn("E2E_REVIEWER_SESSION_STORAGE_JSON", workflow)
        self.assertIn("E2E_EXPECTED_TENANT_ID", workflow)
        self.assertIn("MAF_REAL_RESULT_FACTORY", workflow)
        self.assertIn("MAF_REAL_AUTH_FILE", workflow)
        self.assertLess(
            workflow.index("npm ci --no-audit --no-fund"),
            workflow.index("E2E_OWNER_STORAGE_STATE_JSON"),
        )
        self.assertLess(
            workflow.index(
                'uv sync --locked --project "$RUNNER_TEMP/order-resolution/backend"'
            ),
            workflow.index("MAF_REAL_PROVIDER_AUTH_JSON"),
        )
        for forbidden in (
            "azd up",
            "azd deploy",
            "terraform apply",
            "az deployment",
            "az containerapp update",
            "az containerapp revision activate",
            "az postgres flexible-server firewall-rule create",
            "az postgres flexible-server firewall-rule update",
            "az postgres flexible-server firewall-rule delete",
            "az postgres flexible-server start",
            "az postgres flexible-server stop",
        ):
            self.assertNotIn(forbidden, workflow)

    def test_cloud_failure_injection_is_opt_in_and_bound_to_nonproduction(self):
        workflow = (ROOT / ".github" / "workflows" / "cloud-validation.yml").read_text(
            encoding="utf-8"
        )
        failure_input = workflow.split("      run_failure_injection:\n", 1)[1].split(
            "      failure_target_id:\n", 1
        )[0]
        self.assertIn("default: false", failure_input)
        job = workflow.split("  failure-injection:\n", 1)[1].split(
            "\n  telemetry-correlation:\n", 1
        )[0]
        self.assertIn("needs: exact-active-revision", job)
        self.assertIn("environment: azure-foundry-failure-injection-nonproduction", job)
        self.assertIn("ubuntu-24.04", job)
        self.assertIn("Azure/setup-azd@", job)
        self.assertIn("version: 1.39.1", job)
        self.assertIn("azure/login@", job)
        self.assertIn("FAILURE_TARGET_KIND", job)
        self.assertIn('test "$FAILURE_TARGET_KIND" = "synthetic-nonproduction"', job)
        self.assertIn("workstream-d-active-revision", job)
        self.assertIn("MAF_HOSTED_FAILURE_AUTH_FILE", job)
        self.assertIn("MAF_HOSTED_FAILURE_TARGET_ID", job)
        self.assertIn("gh run view", workflow)
        self.assertIn("--json headSha,conclusion,workflowName", workflow)
        self.assertIn("MAF_HOSTED_DEPLOYMENT_WORKFLOW_PATH", workflow)
        self.assertIn(
            'test "$(jq -r .path <<<"$run_json")" = "$DEPLOYMENT_WORKFLOW_PATH"',
            workflow,
        )
        self.assertIn("workstream-d-active-revision", job)
        self.assertLess(
            job.index("uv sync --locked"),
            job.index("azure/login@"),
        )
        self.assertLess(
            job.index("Require synthetic nonproduction target"),
            job.index("azure/login@"),
        )
        self.assertLess(
            job.index("Restore hosted adapter authentication material"),
            job.index("Run bounded hosted failure injection"),
        )
        provenance_gate = (
            "Block injection without independent source-to-image provenance"
        )
        self.assertIn(provenance_gate, job)
        provenance_step = job.split(f"- name: {provenance_gate}", 1)[1].split(
            "\n      - name:", 1
        )[0]
        self.assertIn("exit 1", provenance_step)
        self.assertLess(
            job.index(provenance_gate),
            job.index("azure/login@"),
        )
        self.assertLess(
            job.index(provenance_gate),
            job.index("Run bounded hosted failure injection"),
        )
        self.assertIn('ACTIONS_ID_TOKEN_REQUEST_TOKEN: ""', job)

    def test_postgres_readiness_waits_for_tcp_and_fails_after_timeout(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("Bash is required to exercise the GitHub Actions step.")

        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        for marker, container in (
            ("      - name: Start isolated PostgreSQL\n", "maf-core-test"),
            ("      - name: Start isolated test PostgreSQL\n", "maf-instance-test"),
        ):
            step = workflow.split(marker, 1)[1].split("      - name:", 1)[0]
            script = textwrap.dedent(
                "for attempt in {1..60}; do\n"
                + step.split("          for attempt in {1..60}; do\n", 1)[1].split(
                    "      - name:", 1
                )[0]
            )
            stub = (
                "count=0\n"
                "docker() {\n"
                f'  if [[ "$*" == "exec maf-instance-test createdb -U blueprint_test order_resolution_test" ]]; then return 0; fi\n'
                f'  [[ "$*" == "exec {container} pg_isready -q -h 127.0.0.1 -U blueprint_test -d blueprint_test" ]] || exit 99\n'
                '  count=$((count + 1)); echo "$count" > "$COUNT_FILE"\n'
                '  [[ "$count" -ge "$READY_AT" ]]\n'
                "}\n"
                "sleep() { :; }\n"
            )
            with tempfile.TemporaryDirectory() as temporary:
                count_file = Path(temporary) / "attempts"
                for ready_at, status, attempts in ((3, 0, "3"), (61, 1, "60")):
                    with self.subTest(container=container, ready_at=ready_at):
                        environment = os.environ.copy()
                        environment.update(
                            COUNT_FILE=count_file.as_posix(), READY_AT=str(ready_at)
                        )
                        result = subprocess.run(
                            [bash, "-e", "-c", stub + script],
                            env=environment,
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        self.assertEqual(
                            result.returncode, status, result.stdout + result.stderr
                        )
                        self.assertEqual(count_file.read_text().strip(), attempts)
                        if status:
                            self.assertIn(
                                "PostgreSQL TCP did not become ready", result.stderr
                            )

        compose = (ROOT / "blueprints" / "maf" / "workflow" / "compose.yaml").read_text(
            encoding="utf-8"
        )
        postgres = compose.split("  postgres:\n", 1)[1].split("\n  api:\n", 1)[0]
        self.assertIn(
            'test: ["CMD-SHELL", "pg_isready -q -h 127.0.0.1 -U blueprint -d blueprint"]',
            postgres,
        )
        self.assertIn("timeout: 3s", postgres)
        self.assertIn("retries: 20", postgres)

    def test_generated_verifier_step_propagates_failures_and_rejects_skips(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("Bash is required to exercise the GitHub Actions step.")

        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        marker = "      - name: Run generated contracts and golden acceptance without skips\n"
        step = workflow.split(marker, 1)[1].split("      - name:", 1)[0]
        self.assertIn("        run: |\n", step)
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        stub = (
            'python() { printf "%s\\n" "$TEST_OUTPUT"; return "$TEST_STATUS"; }\n'
            "uv() {\n"
            '  [[ "$1" == run && "$2" == --locked && "$3" == --project && '
            '"$4" == "$GENERATED_DIR/backend" && "$5" == python ]] || return 99\n'
            "  shift 5\n"
            '  python "$@"\n'
            "}\n"
        )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "app" / "verification").mkdir(parents=True)
            environment = os.environ.copy()
            environment.update(
                GENERATED_DIR=(root / "app").as_posix(),
                RUNNER_TEMP=root.as_posix(),
            )
            for output, status, expected in (
                ("FAILED (failures=1)", 37, 37),
                ("OK (skipped=1)", 0, 1),
                ("OK (expected failures=1)", 0, 1),
                ("OK", 0, 0),
            ):
                with self.subTest(output=output):
                    environment.update(TEST_OUTPUT=output, TEST_STATUS=str(status))
                    result = subprocess.run(
                        [bash, "-e", "-c", stub + script],
                        env=environment,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        result.returncode, expected, result.stdout + result.stderr
                    )


if __name__ == "__main__":
    unittest.main()

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import security_gate


def report(score=None, results=None):
    properties = {} if score is None else {"security-severity": score}
    return {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"rules": [{"id": "test/rule", "properties": properties}]}},
                "results": results if results is not None else [{"ruleId": "test/rule"}],
            }
        ],
    }


def osv_report(results):
    return {"results": results}


def osv_lock_result(path, vulnerabilities=None):
    package = {"package": {"name": "example", "version": "1.0.0", "ecosystem": "PyPI"}}
    if vulnerabilities is not None:
        package["vulnerabilities"] = vulnerabilities
    return {
        "source": {"path": path, "type": "lockfile"},
        "packages": [package],
    }


class SecurityGateTests(unittest.TestCase):
    def test_security_cli_rejects_missing_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            missing = str(Path(temporary) / "missing-report.json")
            for arguments in (
                ["sarif", missing],
                ["secrets", missing],
                ["osv", missing, "--root", temporary, "--scanner-exit-code", "0"],
            ):
                with (
                    self.subTest(command=arguments[0]),
                    patch("sys.argv", ["security_gate.py", *arguments]),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()) as errors,
                ):
                    self.assertEqual(security_gate.main(), 1)
                    self.assertIn("Security evidence failed:", errors.getvalue())

    def test_sarif_suppression_does_not_waive_blocking_finding(self):
        suppressed = report(
            "7.0",
            results=[
                {
                    "ruleId": "test/rule",
                    "suppressions": [{"kind": "external", "status": "accepted"}],
                }
            ],
        )
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(suppressed)),
            patch("sys.argv", ["security_gate.py", "sarif", "unused"]),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as errors,
        ):
            self.assertEqual(security_gate.main(), 1)
            self.assertIn("high=1", output.getvalue())
            self.assertIn("High, critical, or unclassified", errors.getvalue())

    def test_dependency_inventory_ignores_installed_node_modules(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            golden_path = root / "golden-paths/workflows/maf/order-resolution"
            files = (
                root / "pyproject.toml",
                root / "uv.lock",
                golden_path / "backend/pyproject.toml",
                golden_path / "backend/uv.lock",
                golden_path / "package.json",
                golden_path / "frontend/package.json",
                golden_path / "package-lock.json",
                golden_path / "verification/model-requirements.txt",
                golden_path / "frontend/node_modules/example/package.json",
            )
            for path in files:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            (golden_path / "package-lock.json").write_text(
                json.dumps({"packages": {"frontend": {"name": "frontend"}}}), encoding="utf-8"
            )
            tracked = "\0".join(path.relative_to(root).as_posix() for path in files[:-1])
            with patch(
                "scripts.security_gate.subprocess.run",
                return_value=SimpleNamespace(stdout=tracked.encode()),
            ):
                discovered = security_gate._dependency_files(root)
            self.assertEqual(
                discovered,
                {
                    root / "uv.lock",
                    golden_path / "backend/uv.lock",
                    golden_path / "package-lock.json",
                    golden_path / "verification/model-requirements.txt",
                },
            )

    def test_scan_report_thresholds_and_invalid_evidence(self):
        for score, expected in (
            ("9.0", {"critical": 1, "high": 0, "other": 0, "unknown": 0}),
            ("9.9", {"critical": 1, "high": 0, "other": 0, "unknown": 0}),
            ("8.9", {"critical": 0, "high": 1, "other": 0, "unknown": 0}),
            ("7.0", {"critical": 0, "high": 1, "other": 0, "unknown": 0}),
            ("6.9", {"critical": 0, "high": 0, "other": 1, "unknown": 0}),
        ):
            with (
                self.subTest(score=score),
                patch("pathlib.Path.read_text", return_value=json.dumps(report(score))),
            ):
                self.assertEqual(security_gate.sarif("unused"), expected)
        extension_report = report("7.8")
        extension_run = extension_report["runs"][0]
        extension_rule = extension_run["tool"]["driver"]["rules"].pop()
        extension_run["tool"]["extensions"] = [{"rules": [extension_rule]}]
        with patch("pathlib.Path.read_text", return_value=json.dumps(extension_report)):
            counts = security_gate.sarif("unused")
        self.assertEqual(counts, {"critical": 0, "high": 1, "other": 0, "unknown": 0})

        for score in ("7.0", "8.9", "9.0"):
            with (
                self.subTest(blocking_score=score),
                patch("pathlib.Path.read_text", return_value=json.dumps(report(score))),
                patch("sys.argv", ["security_gate.py", "sarif", "unused"]),
            ):
                output = io.StringIO()
                errors = io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors):
                    self.assertEqual(security_gate.main(), 1)
                self.assertIn("CodeQL findings:", output.getvalue())
                self.assertIn("finding", errors.getvalue())

        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(report("6.9"))),
            patch("sys.argv", ["security_gate.py", "sarif", "unused"]),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(security_gate.main(), 0)
            self.assertIn("other=1", output.getvalue())

        for value in (
            report("not-a-score"),
            report("11"),
            report(),
            {"runs": []},
            report(results=[{}]),
        ):
            with (
                self.subTest(value=value),
                patch("pathlib.Path.read_text", return_value=json.dumps(value)),
                self.assertRaises(security_gate.EvidenceError),
            ):
                security_gate.sarif("unused")

        with patch("pathlib.Path.read_text", return_value="[]"):
            security_gate.secret_report("unused")
        for value in ({"findings": []}, [{"Secret": "sensitive-value"}]):
            with (
                self.subTest(secret_report=value),
                patch("pathlib.Path.read_text", return_value=json.dumps(value)),
                self.assertRaises(security_gate.EvidenceError),
            ):
                security_gate.secret_report("unused")

        expected = {
            Path("/repo/uv.lock"),
            Path("/repo/security-generated/backend/uv.lock"),
        }
        clean_osv = osv_report([osv_lock_result(str(path)) for path in expected])
        with patch("pathlib.Path.read_text", return_value=json.dumps(clean_osv)):
            security_gate.osv_report("unused", "/repo", 0, expected)
        requirements_path = Path("/repo/requirements.txt")
        requirements_expected = expected | {requirements_path}
        requirements_result = {
            "source": {"path": str(requirements_path), "type": "unknown"},
            "packages": [],
        }
        requirements_osv = osv_report(
            [*(osv_lock_result(str(path)) for path in expected), requirements_result]
        )
        with patch("pathlib.Path.read_text", return_value=json.dumps(requirements_osv)):
            security_gate.osv_report("unused", "/repo", 0, requirements_expected)
        model_requirements = Path("/repo/model-requirements.txt")
        model_osv = osv_report(
            [
                *(osv_lock_result(str(path)) for path in expected),
                {"source": {"path": str(model_requirements), "type": "unknown"}, "packages": []},
            ]
        )
        with patch("pathlib.Path.read_text", return_value=json.dumps(model_osv)):
            security_gate.osv_report("unused", "/repo", 0, expected | {model_requirements})
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(model_osv)),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.osv_report("unused", "/repo", 0, expected)
        unexpected_source = osv_report(
            [
                *[osv_lock_result(str(path)) for path in expected],
                {
                    "source": {"path": "/repo/README.txt", "type": "unknown"},
                    "packages": [],
                },
            ]
        )
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(unexpected_source)),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.osv_report("unused", "/repo", 0, expected)
        high_osv = osv_report(
            [
                osv_lock_result(
                    str(path),
                    [
                        {
                            "id": "OSV-HIGH",
                            "database_specific": {"severity": "low"},
                            "severity": [
                                {
                                    "type": "CVSS_V3",
                                    "score": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
                                }
                            ],
                        }
                    ],
                )
                if path.name == "uv.lock" and "security-generated" in str(path)
                else osv_lock_result(str(path))
                for path in expected
            ]
        )
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(high_osv)),
            self.assertRaisesRegex(security_gate.EvidenceError, "High, critical, or unclassified"),
        ):
            security_gate.osv_report("unused", "/repo", 1, expected)
        lower_osv = osv_report(
            [
                osv_lock_result(
                    str(path),
                    [
                        {"id": "OSV-MEDIUM", "database_specific": {"severity": "medium"}},
                        {"id": "OSV-LOW", "database_specific": {"severity": "low"}},
                    ],
                )
                if path.name == "uv.lock" and "security-generated" in str(path)
                else osv_lock_result(str(path))
                for path in expected
            ]
        )
        with patch("pathlib.Path.read_text", return_value=json.dumps(lower_osv)):
            output = io.StringIO()
            with redirect_stdout(output):
                security_gate.osv_report("unused", "/repo", 1, expected)
            self.assertIn("medium=1", output.getvalue())
            self.assertIn("low=1", output.getvalue())
        critical_osv = osv_report(
            [
                osv_lock_result(
                    str(path),
                    [
                        {
                            "id": "OSV-TEST",
                            "severity": [
                                {
                                    "type": "CVSS_V3",
                                    "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                                }
                            ],
                        }
                    ],
                )
                if path.name == "uv.lock" and "security-generated" in str(path)
                else osv_lock_result(str(path))
                for path in expected
            ]
        )
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(critical_osv)),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.osv_report("unused", "/repo", 1, expected)
        unknown_osv = osv_report(
            [
                osv_lock_result(
                    str(path),
                    [{"id": "OSV-UNKNOWN", "severity": []}]
                    if "security-generated" in str(path)
                    else [],
                )
                for path in expected
            ]
        )
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(unknown_osv)),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.osv_report("unused", "/repo", 1, expected)
        incomplete_osv = osv_report([osv_lock_result("/repo/uv.lock")])
        with (
            patch("pathlib.Path.read_text", return_value=json.dumps(incomplete_osv)),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.osv_report("unused", "/repo", 0, expected)

        sha = "a" * 40
        with patch("scripts.security_gate.subprocess.run") as git:
            git.return_value.stdout = f"{sha}\n".encode()
            security_gate.revision(sha)
            with self.assertRaises(security_gate.EvidenceError):
                security_gate.revision("b" * 40)

    def test_ci_requires_same_pr_exact_head_and_every_named_job(self):
        sha = "a" * 40
        run = {
            "id": 42,
            "head_sha": sha,
            "path": ".github/workflows/ci.yml",
            "pull_requests": [{"number": 62}],
            "status": "completed",
            "conclusion": "success",
        }
        names = (
            "contracts",
            "mini-ecommerce-frontend",
            "mini-ecommerce-backend",
            "mini-ecommerce-infrastructure",
            "mini-ecommerce-verification",
            "maf-infrastructure",
            "maf-core",
            "maf-offline-synthetic",
            "maf-frontend",
            "maf-compose",
            "maf-independent",
            "maf-browser",
            "langgraph-backend",
            "langgraph-hosted",
            "langgraph-business",
            "langgraph-evidence-tools",
            "langgraph-infrastructure",
            "langgraph-frontend",
            "langgraph-browser",
            "langgraph-compose",
        )
        jobs = [{"name": name, "status": "completed", "conclusion": "success"} for name in names]
        with patch.object(
            security_gate,
            "api",
            side_effect=[
                {"workflow_runs": [run]},
                {"jobs": jobs},
            ],
        ):
            security_gate.ci("owner/repo", sha, 62, attempts=1)
        with (
            patch.object(
                security_gate,
                "api",
                side_effect=[
                    {"workflow_runs": [run]},
                    {"jobs": [job for job in jobs if not job["name"].startswith("langgraph-")]},
                ],
            ),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.ci("owner/repo", sha, 62, attempts=1)
        jobs[-1]["conclusion"] = "skipped"
        with (
            patch.object(
                security_gate,
                "api",
                side_effect=[
                    {"workflow_runs": [run]},
                    {"jobs": jobs},
                ],
            ),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.ci("owner/repo", sha, 62, attempts=1)
        with (
            patch.object(security_gate, "api", return_value={"workflow_runs": [run]}),
            self.assertRaises(security_gate.EvidenceError),
        ):
            security_gate.ci("owner/repo", sha, 63, attempts=1)


if __name__ == "__main__":
    unittest.main()

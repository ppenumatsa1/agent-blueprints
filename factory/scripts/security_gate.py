"""Fail-closed evaluation of GitHub security evidence without exposing secrets."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


class EvidenceError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api(path):
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    token = os.environ["GITHUB_TOKEN"]
    url = base + path
    results = []
    seen = set()
    while url:
        if url in seen or not url.startswith(base + "/"):
            raise EvidenceError("Invalid or cyclic API pagination")
        seen.add(url)
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
                body = response.read()
                links = response.headers.get("Link", "")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            status = getattr(exc, "code", "unavailable")
            raise EvidenceError(f"GitHub API evidence unavailable (HTTP {status})") from None
        try:
            data = json.loads(body)
        except (ValueError, UnicodeError):
            raise EvidenceError("GitHub API returned invalid evidence") from None
        if not isinstance(data, list):
            if seen != {url} or links:
                raise EvidenceError("Invalid paginated GitHub API evidence")
            return data
        results.extend(data)
        match = re.search(r'<([^>]+)>;\s*rel="next"', links)
        url = match.group(1) if match else None
    return results


def sarif(path):
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        runs = document["runs"]
        if document["version"] != "2.1.0" or not isinstance(runs, list) or not runs:
            raise ValueError()
        counts = {"critical": 0, "high": 0, "other": 0, "unknown": 0}
        for run in runs:
            tool = run["tool"]
            driver = tool["driver"]
            results = run["results"]
            extensions = tool.get("extensions", [])
            if (
                not isinstance(driver, dict)
                or not isinstance(driver.get("rules"), list)
                or not isinstance(extensions, list)
                or not isinstance(results, list)
            ):
                raise ValueError()
            by_id = {}
            for component in [driver, *extensions]:
                if not isinstance(component, dict) or not isinstance(
                    component.get("rules", []), list
                ):
                    raise ValueError()
                for rule in component.get("rules", []):
                    if not isinstance(rule, dict) or not isinstance(rule.get("id"), str):
                        raise ValueError()
                    rule_id = rule["id"]
                    if rule_id in by_id and by_id[rule_id] != rule:
                        raise ValueError()
                    by_id[rule_id] = rule
            for result in results:
                rule = by_id[result["ruleId"]]
                score = rule.get("properties", {}).get("security-severity")
                if score is None:
                    counts["unknown"] += 1
                    continue
                score = float(score)
                if not 0 <= score <= 10:
                    raise ValueError()
                level = "critical" if score >= 9 else "high" if score >= 7 else "other"
                counts[level] += 1
        if counts["unknown"]:
            raise EvidenceError("Unclassified CodeQL finding")
        return counts
    except (OSError, UnicodeError, ValueError, TypeError, KeyError):
        raise EvidenceError("Missing or invalid SARIF evidence") from None


def secret_report(path):
    try:
        findings = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(findings, list) or any(not isinstance(item, dict) for item in findings):
            raise ValueError()
    except (OSError, UnicodeError, ValueError, TypeError):
        raise EvidenceError("Missing or invalid secret-scan report") from None
    print(f"Gitleaks findings: {len(findings)}")
    if findings:
        raise EvidenceError("Secret-scan finding")


_LOCKFILE_NAMES = {
    "Pipfile.lock",
    "poetry.lock",
    "pdm.lock",
    "pylock.toml",
    "uv.lock",
    "go.mod",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "Cargo.lock",
    "go.sum",
    "composer.lock",
    "Gemfile.lock",
    "gems.locked",
    "pubspec.lock",
    "mix.lock",
    "pom.xml",
    "gradle.lockfile",
    "packages.lock.json",
    "packages.config",
    "deps.json",
    "renv.lock",
}


def _is_requirements_file(path):
    return path.name.endswith(".txt") and (
        path.name.startswith("requirements") or path.name.endswith("-requirements.txt")
    )


def _is_dependency_file(path):
    return path.name in _LOCKFILE_NAMES or _is_requirements_file(path)


def _dependency_files(root):
    root = Path(root).resolve()
    try:
        tracked = (
            subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            .stdout.decode("utf-8")
            .split("\0")
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise EvidenceError("Unable to inventory checked-out dependency manifests") from None
    inventory = {(root / name).resolve() for name in tracked if name}
    manifests = {
        path
        for path in inventory
        if path.name
        in {
            "pyproject.toml",
            "package.json",
            "Pipfile",
            "Cargo.toml",
            "Gemfile",
            "composer.json",
        }
    }
    companions = {
        "pyproject.toml": {
            "Pipfile.lock",
            "poetry.lock",
            "pdm.lock",
            "pylock.toml",
            "uv.lock",
        },
        "package.json": {
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
            "bun.lock",
            "bun.lockb",
        },
        "Pipfile": {"Pipfile.lock"},
        "Cargo.toml": {"Cargo.lock"},
        "Gemfile": {"Gemfile.lock"},
        "composer.json": {"composer.lock"},
    }
    for manifest in manifests:
        sibling_names = {path.name for path in inventory if path.parent == manifest.parent}
        if manifest.name == "package.json":
            workspace_lock = manifest.parent.parent / "package-lock.json"
            if workspace_lock in inventory:
                try:
                    lock = json.loads(workspace_lock.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise EvidenceError("Cannot read the npm workspace lockfile") from None
                packages = lock.get("packages") if isinstance(lock, dict) else None
                if not isinstance(packages, dict):
                    raise EvidenceError("Invalid npm workspace lockfile")
                package = packages.get(manifest.parent.name)
                if isinstance(package, dict):
                    sibling_names.add("package-lock.json")
        has_requirements = manifest.name == "pyproject.toml" and any(
            name.startswith("requirements") and name.endswith(".txt") for name in sibling_names
        )
        if not sibling_names.intersection(companions[manifest.name]) and not has_requirements:
            raise EvidenceError(f"Dependency manifest lacks a supported lockfile: {manifest.name}")
    files = {path for path in inventory if _is_dependency_file(path)}
    if not any(path.name == "uv.lock" for path in files):
        raise EvidenceError("No uv.lock dependency graph is present for scanning")
    return files


def _osv_severity(vulnerability):
    ranks = {"unknown": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
    classified = []
    database_specific = vulnerability.get("database_specific", {})
    if not isinstance(database_specific, dict):
        raise ValueError()
    label = str(database_specific.get("severity", "")).casefold()
    if label in {"critical", "high", "medium", "low"}:
        classified.append(label)
    severity = vulnerability.get("severity", [])
    if not isinstance(severity, list):
        raise ValueError()
    for item in severity:
        if not isinstance(item, dict):
            raise ValueError()
        score = item.get("score")
        if isinstance(score, (int, float)):
            if not 0 <= score <= 10:
                raise ValueError()
            classified.append(
                "critical"
                if score >= 9
                else "high"
                if score >= 7
                else "medium"
                if score >= 4
                else "low"
            )
        elif isinstance(score, str):
            try:
                numeric_score = float(score)
            except ValueError:
                numeric_score = _cvss3_score(score)
                if numeric_score is None:
                    continue
            if not 0 <= numeric_score <= 10:
                raise ValueError()
            classified.append(
                "critical"
                if numeric_score >= 9
                else "high"
                if numeric_score >= 7
                else "medium"
                if numeric_score >= 4
                else "low"
            )
    return max(classified, key=ranks.__getitem__) if classified else "unknown"


def _cvss3_score(vector):
    if not vector.startswith(("CVSS:3.0/", "CVSS:3.1/")):
        return None
    metrics = {}
    for metric in vector.split("/")[1:]:
        if ":" not in metric:
            return None
        key, value = metric.split(":", 1)
        metrics[key] = value
    required = ("AV", "AC", "PR", "UI", "S", "C", "I", "A")
    if any(key not in metrics for key in required):
        return None
    values = {
        "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
        "AC": {"L": 0.77, "H": 0.44},
        "UI": {"N": 0.85, "R": 0.62},
        "C": {"H": 0.56, "L": 0.22, "N": 0},
        "I": {"H": 0.56, "L": 0.22, "N": 0},
        "A": {"H": 0.56, "L": 0.22, "N": 0},
    }
    try:
        scope_changed = metrics["S"] == "C"
        privilege = {
            "N": 0.85,
            "L": 0.68 if scope_changed else 0.62,
            "H": 0.5 if scope_changed else 0.27,
        }[metrics["PR"]]
        exploitability = (
            8.22
            * values["AV"][metrics["AV"]]
            * values["AC"][metrics["AC"]]
            * privilege
            * values["UI"][metrics["UI"]]
        )
        impact_sub = 1 - (
            (1 - values["C"][metrics["C"]])
            * (1 - values["I"][metrics["I"]])
            * (1 - values["A"][metrics["A"]])
        )
        if impact_sub == 0:
            return 0
        impact = (
            6.42 * impact_sub
            if not scope_changed
            else 7.52 * (impact_sub - 0.029) - 3.25 * (impact_sub - 0.02) ** 15
        )
        base = (
            min(impact + exploitability, 10)
            if not scope_changed
            else min(1.08 * (impact + exploitability), 10)
        )
        return math.ceil(base * 10 - 1e-8) / 10
    except KeyError:
        return None


def osv_report(path, root, scanner_exit_code, expected_files=None):
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        results = document["results"]
        if not isinstance(results, list):
            raise ValueError()
        expected = set(expected_files) if expected_files is not None else _dependency_files(root)
        expected = {Path(item).resolve() for item in expected}
        seen = set()
        findings = 0
        severities = {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0}
        for result in results:
            source = result["source"]
            if not isinstance(source, dict):
                raise ValueError()
            source_path = Path(source["path"])
            if not source_path.is_absolute():
                source_path = Path(root) / source_path
            source_path = source_path.resolve()
            if source_path not in expected:
                raise ValueError()
            source_type = source.get("type")
            if source_type != "lockfile" and not (
                source_type == "unknown" and _is_requirements_file(source_path)
            ):
                raise ValueError()
            seen.add(source_path)
            packages = result["packages"]
            if not isinstance(packages, list):
                raise ValueError()
            for package in packages:
                package_info = package["package"]
                if not isinstance(package_info, dict) or not all(
                    isinstance(package_info.get(field), str) and package_info[field]
                    for field in ("name", "version")
                ):
                    raise ValueError()
                vulnerabilities = package.get("vulnerabilities", [])
                if not isinstance(vulnerabilities, list):
                    raise ValueError()
                for vulnerability in vulnerabilities:
                    if not isinstance(vulnerability, dict) or not isinstance(
                        vulnerability.get("id"), str
                    ):
                        raise ValueError()
                    findings += 1
                    severities[_osv_severity(vulnerability)] += 1
        if not expected or seen != expected or scanner_exit_code not in (0, 1):
            raise ValueError()
        if (findings > 0) != (scanner_exit_code == 1):
            raise ValueError()
    except (
        OSError,
        UnicodeError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
    ):
        raise EvidenceError("Missing, incomplete, or invalid OSV dependency evidence") from None
    print(
        "OSV vulnerabilities: "
        + ", ".join(f"{level}={count}" for level, count in severities.items())
    )
    if severities["critical"] or severities["high"] or severities["unknown"]:
        raise EvidenceError("High, critical, or unclassified dependency vulnerability")


def revision(expected):
    if not re.fullmatch(r"[0-9a-f]{40,64}", expected):
        raise EvidenceError("Invalid expected source revision")
    try:
        checked_out = (
            subprocess.run(
                ["git", "rev-parse", "HEAD"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            .stdout.decode("ascii")
            .strip()
        )
        if checked_out != expected:
            raise EvidenceError("Checked-out source does not match the required PR revision")
        print(f"Verified source revision: {expected}")
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise EvidenceError("Unable to verify checked-out source revision") from None


def ci(repo, sha, number, attempts=60, pause=30):
    path = f"/repos/{repo}/actions/workflows/ci.yml/runs?event=pull_request&head_sha={sha}&per_page=100"
    expected = {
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
    }
    for attempt in range(attempts):
        response = api(path)
        runs = response.get("workflow_runs", []) if isinstance(response, dict) else []
        matching = [
            run
            for run in runs
            if run.get("head_sha") == sha
            and run.get("path") == ".github/workflows/ci.yml"
            and any(pr.get("number") == number for pr in run.get("pull_requests", []))
        ]
        if matching:
            run = max(matching, key=lambda item: item["id"])
            if run.get("status") == "completed":
                if run.get("conclusion") != "success":
                    raise EvidenceError("Exact-head CI failed or was cancelled")
                jobs_response = api(f"/repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")
                jobs = jobs_response.get("jobs") if isinstance(jobs_response, dict) else None
                if not isinstance(jobs, list) or jobs_response.get("total_count", len(jobs)) > len(
                    jobs
                ):
                    raise EvidenceError("CI job evidence unavailable")
                found = {job.get("name"): job for job in jobs}
                if not all(
                    found.get(name, {}).get("status") == "completed"
                    and found[name].get("conclusion") == "success"
                    for name in expected
                ):
                    raise EvidenceError("Required CI job evidence missing or unsuccessful")
                print(
                    f"CI run {run['id']} succeeded for PR head {sha}; independent shards verify that exact head."
                )
                return
        if attempt + 1 < attempts:
            time.sleep(pause)
    raise EvidenceError("Exact-head CI evidence unavailable or incomplete")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sarif_parser = sub.add_parser("sarif")
    sarif_parser.add_argument("path")
    secrets_parser = sub.add_parser("secrets")
    secrets_parser.add_argument("path")
    osv_parser = sub.add_parser("osv")
    osv_parser.add_argument("path")
    osv_parser.add_argument("--root", default=".")
    osv_parser.add_argument("--scanner-exit-code", required=True, type=int)
    revision_parser = sub.add_parser("revision")
    revision_parser.add_argument("--expected", required=True)
    sub.add_parser("ci")
    args = parser.parse_args()
    try:
        if args.command == "sarif":
            counts = sarif(args.path)
            print(
                f"CodeQL findings: critical={counts['critical']}; high={counts['high']}; "
                f"other={counts['other']}; unknown={counts['unknown']}"
            )
            if counts["critical"] or counts["high"] or counts["unknown"]:
                raise EvidenceError("High, critical, or unclassified CodeQL finding")
        elif args.command == "secrets":
            secret_report(args.path)
        elif args.command == "osv":
            osv_report(args.path, args.root, args.scanner_exit_code)
        elif args.command == "revision":
            revision(args.expected)
        else:
            ci(
                os.environ["GITHUB_REPOSITORY"],
                os.environ["HEAD_SHA"],
                int(os.environ["PR_NUMBER"]),
            )
    except (EvidenceError, KeyError, ValueError) as exc:
        print(f"Security evidence failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

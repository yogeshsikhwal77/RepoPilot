"""Validate SWE-bench Lite tasks before live repair evaluation."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile

from pathlib import Path

from datasets import load_dataset


ROOT = Path(__file__).resolve().parent
TASK_FILE = ROOT / "datasets" / "task_ids.txt"
REPOS_DIR = ROOT / ".repos"
REPORT_DIR = ROOT / "reports"


def parse_list(value):
    if isinstance(value, list):
        return value

    if isinstance(value, str):
        return json.loads(value)

    return []


def load_ids():
    return [
        line.strip()
        for line in TASK_FILE.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
        and not line.strip().startswith("#")
    ]


def git(repo, *args, data=None, env=None):
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", *args],
        cwd=repo,
        input=data,
        capture_output=True,
        env=env,
        check=False,
        timeout=120,
    )


def validate_task(row):
    task_id = row["instance_id"]
    repo_name = row["repo"]
    commit = row["base_commit"]

    repo = REPOS_DIR / repo_name.replace("/", "__")

    fail_tests = parse_list(row["FAIL_TO_PASS"])
    pass_tests = parse_list(row["PASS_TO_PASS"])

    test_patch = row.get("test_patch") or ""

    result = {
        "task_id": task_id,
        "repo": repo_name,
        "base_commit": commit,
        "fail_to_pass": len(fail_tests),
        "pass_to_pass": len(pass_tests),
        "repository_available": False,
        "commit_available": False,
        "test_patch_applicable": False,
        "status": "pending",
    }

    if not (repo / ".git").exists():
        result["status"] = "repository_missing"
        return result

    result["repository_available"] = True

    check = git(
        repo,
        "cat-file",
        "-e",
        f"{commit}^{{commit}}",
    )

    if check.returncode != 0:
        result["status"] = "commit_missing"
        return result

    result["commit_available"] = True

    if not fail_tests:
        result["status"] = "missing_failure_tests"
        return result

    if not pass_tests:
        result["status"] = "missing_regression_tests"
        return result

    if not test_patch.strip():
        result["status"] = "missing_test_patch"
        return result

    # Use a temporary Git index to avoid modifying
    # the repository or its current checkout.

    with tempfile.TemporaryDirectory() as temp:
        env = os.environ.copy()

        env["GIT_INDEX_FILE"] = str(
            Path(temp) / "evaluation.index"
        )

        index_result = git(
            repo,
            "read-tree",
            commit,
            env=env,
        )

        if index_result.returncode != 0:
            result["status"] = "index_error"

            result["error"] = index_result.stderr.decode(
                errors="replace"
            )[:500]

            return result

        patch_result = git(
            repo,
            "apply",
            "--cached",
            "--check",
            "-",
            data=test_patch.encode("utf-8"),
            env=env,
        )

        if patch_result.returncode != 0:
            result["status"] = "test_patch_failed"

            result["error"] = patch_result.stderr.decode(
                errors="replace"
            )[:500]

            return result

    result["test_patch_applicable"] = True
    result["status"] = "ready"

    return result


def main():
    print("=" * 60)
    print("RepoPilot — SWE-bench Lite Validation")
    print("=" * 60)

    task_ids = load_ids()

    print(f"Configured tasks: {len(task_ids)}")
    print("Loading dataset...")

    dataset = load_dataset(
        "princeton-nlp/SWE-bench_Lite",
        split="test",
    )

    rows = {
        row["instance_id"]: row
        for row in dataset
        if row["instance_id"] in task_ids
    }

    results = []

    for index, task_id in enumerate(task_ids, 1):
        print(
            f"\n[{index}/{len(task_ids)}] {task_id}",
            flush=True,
        )

        if task_id not in rows:
            result = {
                "task_id": task_id,
                "status": "dataset_missing",
            }

        else:
            try:
                result = validate_task(rows[task_id])

            except Exception as exc:
                result = {
                    "task_id": task_id,
                    "status": "error",
                    "error": str(exc),
                }

        results.append(result)

        print("Status:", result["status"])

        print(
            "Fail-to-pass tests:",
            result.get("fail_to_pass", 0),
        )

        print(
            "Pass-to-pass tests:",
            result.get("pass_to_pass", 0),
        )

        if result.get("error"):
            print("Error:", result["error"])

    ready = sum(
        result["status"] == "ready"
        for result in results
    )

    total_failure_tests = sum(
        result.get("fail_to_pass", 0)
        for result in results
    )

    total_regression_tests = sum(
        result.get("pass_to_pass", 0)
        for result in results
    )

    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)

    print(f"Tasks: {len(results)}")
    print(f"Ready: {ready}/{len(results)}")
    print(f"Failure tests: {total_failure_tests}")
    print(f"Regression tests: {total_regression_tests}")

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = REPORT_DIR / "swebench_validation.json"

    output.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print(f"\nReport saved: {output}")

    return 0 if ready == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
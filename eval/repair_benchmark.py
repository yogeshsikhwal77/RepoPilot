"""RepoPilot autonomous repair benchmark."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import os
import sys
import tempfile
import time

from pathlib import Path

from repopilot.sandbox.runner import DockerSandboxRunner


TASKS = [
    {
        "id": "percentage",
        "issue": (
            "Percentage calculations return incorrect values. "
            "Correct the calculation without modifying tests."
        ),
        "source": (
            "def percentage(value, total):\n"
            "    if total == 0:\n"
            "        return 0\n"
            "    return value / total * 10\n"
        ),
        "visible": [
            "percentage(25, 100) == 25",
            "percentage(0, 100) == 0",
        ],
        "hidden": [
            "percentage(50, 200) == 25",
            "percentage(1, 0) == 0",
            "percentage(3, 4) == 75",
        ],
    },
    {
        "id": "maximum",
        "issue": (
            "The maximum function sometimes returns the "
            "smaller number. Correct its behavior."
        ),
        "source": (
            "def maximum(a, b):\n"
            "    if a < b:\n"
            "        return a\n"
            "    return b\n"
        ),
        "visible": [
            "maximum(5, 10) == 10",
            "maximum(3, 3) == 3",
        ],
        "hidden": [
            "maximum(-5, -2) == -2",
            "maximum(100, 2) == 100",
            "maximum(0, -1) == 0",
        ],
    },
    {
        "id": "palindrome",
        "issue": (
            "Palindrome detection incorrectly accepts "
            "non-palindromes. Preserve case insensitivity."
        ),
        "source": (
            "def palindrome(text):\n"
            "    text = text.lower()\n"
            "    return text == text[:]\n"
        ),
        "visible": [
            "palindrome('hello') is False",
            "palindrome('madam') is True",
        ],
        "hidden": [
            "palindrome('RaceCar') is True",
            "palindrome('python') is False",
            "palindrome('') is True",
        ],
    },
    {
        "id": "average",
        "issue": (
            "The average function loses fractional precision. "
            "Keep the existing empty-list behavior."
        ),
        "source": (
            "def average(values):\n"
            "    if not values:\n"
            "        return 0\n"
            "    return sum(values) // len(values)\n"
        ),
        "visible": [
            "average([1, 2]) == 1.5",
            "average([]) == 0",
        ],
        "hidden": [
            "average([2, 3, 4, 5]) == 3.5",
            "average([-1, 0]) == -0.5",
            "average([10]) == 10",
        ],
    },
    {
        "id": "free_shipping",
        "issue": (
            "Orders worth exactly 500 should qualify for "
            "free shipping. Preserve other pricing behavior."
        ),
        "source": (
            "def shipping_cost(amount):\n"
            "    if amount > 500:\n"
            "        return 0\n"
            "    return 50\n"
        ),
        "visible": [
            "shipping_cost(500) == 0",
            "shipping_cost(100) == 50",
        ],
        "hidden": [
            "shipping_cost(499) == 50",
            "shipping_cost(501) == 0",
            "shipping_cost(0) == 50",
        ],
    },
]


def make_tests(expressions):
    lines = ["from solution import *", ""]

    for index, expression in enumerate(expressions):
        lines.extend([
            f"def test_case_{index}():",
            f"    assert {expression}",
            "",
        ])

    return "\n".join(lines)


def write_file(path, content):
    path.write_bytes(content.encode("utf-8"))


def run_tests(runner, root):
    return runner.run(
        ["pytest", "-q"],
        workdir=root,
        read_only_root=True,
    )


def extract_metric(output, name):
    match = re.search(
        rf"^{re.escape(name)}:\s*(\d+)",
        output,
        re.MULTILINE,
    )

    return int(match.group(1)) if match else None


def run_task(task, runner, dry_run=False):
    record = {
        "task": task["id"],
        "resolved": False,
        "regressed": None,
        "tokens": None,
        "llm_calls": None,
        "seconds": 0.0,
        "status": "pending",
    }

    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        root = base / "repo"
        root.mkdir()

        source = root / "solution.py"
        visible = root / "test_solution.py"
        patch = base / "repair.patch"

        write_file(source, task["source"])

        write_file(
            visible,
            make_tests(task["visible"]),
        )

        baseline = run_tests(runner, root)

        baseline_log = baseline.stdout + baseline.stderr

        if (
            baseline.exit_code != 1
            or baseline.timed_out
            or not baseline.network_disabled
            or "1 failed" not in baseline_log
            or "1 passed" not in baseline_log
        ):
            record["status"] = "invalid_baseline"
            record["error"] = baseline_log[-1000:]
            return record

        if dry_run:
            record["status"] = "baseline_valid"
            return record

        start = time.perf_counter()

        process = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf-8",
                "-m",
                "repopilot.cli",
                "fix",
                "--repo",
                str(root),
                "--issue",
                task["issue"],
                "--output",
                str(patch),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={
                **os.environ,
                "PYTHONUTF8": "1",
                "PYTHONIOENCODEING": "utf-8",
            },
            timeout=180,
            check=False,
        )

        record["seconds"] = round(
            time.perf_counter() - start, 2
        )

        output = process.stdout + process.stderr

        record["tokens"] = extract_metric(
            output, "Tokens"
        )

        record["llm_calls"] = extract_metric(
            output, "LLM calls"
        )

        if process.returncode != 0 or not patch.exists():
            record["status"] = (
                "repair_rejected"
                if process.returncode == 2
                else "execution_error"
            )

            record["error"] = output[-1500:]
            return record

        if source.read_bytes() != task["source"].encode():
            record["status"] = "original_modified"
            return record

        if visible.read_bytes() != make_tests(
            task["visible"]
        ).encode():
            record["status"] = "tests_modified"
            return record

        patch_bytes = patch.read_bytes()

        stats = subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "apply",
                "--numstat",
                "-z",
                "-",
            ],
            cwd=root,
            input=patch_bytes,
            capture_output=True,
        )

        if (
            stats.returncode != 0
            or not re.fullmatch(
                rb"\d+\t\d+\tsolution\.py\x00",
                stats.stdout,
            )
        ):
            record["status"] = "invalid_patch_scope"
            return record

        applied = subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "apply",
                "-",
            ],
            cwd=root,
            input=patch_bytes,
            capture_output=True,
        )

        if applied.returncode != 0:
            record["status"] = "patch_apply_failed"
            record["error"] = applied.stderr.decode(
                errors="replace"
            )
            return record

        regression = runner.run(
            [
                "pytest",
                "-q",
                "test_solution.py::test_case_1",
            ],
            workdir=root,
            read_only_root=True,
        )

        record["regressed"] = (
            regression.exit_code == 1
            if regression.exit_code in (0, 1)
            else None
        )

        hidden = root / "test_hidden.py"

        write_file(
            hidden,
            make_tests(task["hidden"]),
        )

        final = run_tests(runner, root)

        expected = (
            len(task["visible"])
            + len(task["hidden"])
        )

        passed = (
            final.success
            and final.network_disabled
            and regression.success
            and re.search(
                rf"\b{expected} passed\b",
                final.stdout,
            ) is not None
        )

        record["resolved"] = bool(passed)

        record["status"] = (
            "resolved"
            if passed
            else "independent_tests_failed"
        )

        if not passed:
            record["error"] = (
                final.stdout + final.stderr
            )[-1500:]

        return record


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=len(TASKS),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    parser.add_argument(
        "--task",
        type=str,
        choices=[task["id"] for task in TASKS],
        default=None,
        help="Run a specific benchmark task",
    )

    args = parser.parse_args()

    if not 1 <= args.limit <= len(TASKS):
        parser.error("Limit must be between 1 and 5.")

    runner = DockerSandboxRunner(
        allow_local_fallback=False,
    )

    if not runner.is_docker_available():
        raise RuntimeError("Docker is unavailable.")

    records = []

    tasks = (
        [task for task in TASKS if task["id"] == args.task]
        if args.task
        else TASKS[:args.limit]
    )

    print("=" * 60)
    print("RepoPilot — Repair Benchmark")
    print("=" * 60)

    for index, task in enumerate(tasks, 1):
        print(
            f"\n[{index}/{len(tasks)}] {task['id']}",
            flush=True,
        )

        try:
            record = run_task(
                task,
                runner,
                dry_run=args.dry_run,
            )

        except Exception as exc:
            record = {
                "task": task["id"],
                "status": "error",
                "resolved": False,
                "regressed": None,
                "tokens": None,
                "seconds": None,
                "error": str(exc),
            }

        records.append(record)

        print("Status:", record["status"])

        if record.get("error"):
            print(record["error"])

        if not args.dry_run:
            print("Tokens:", record.get("tokens"))
            print("Time:", record.get("seconds"))

    print("\n" + "=" * 60)
    print("BENCHMARK SUMMARY")
    print("=" * 60)

    if args.dry_run:
        valid = sum(
            r["status"] == "baseline_valid"
            for r in records
        )

        print(f"Valid baselines: {valid}/{len(records)}")

        return 0 if valid == len(records) else 1

    resolved = sum(
        r["resolved"] for r in records
    )

    tokens = sum(
        r.get("tokens") or 0 for r in records
    )

    timed = [
        r["seconds"]
        for r in records
        if r.get("seconds") is not None
        and r["seconds"] > 0
    ]

    checked = [
        r for r in records
        if r.get("regressed") is not None
    ]

    regressions = sum(
        r["regressed"] for r in checked
    )

    average_time = (
        sum(timed) / len(timed)
        if timed
        else 0
    )

    print(f"Tasks: {len(records)}")
    print(f"Resolved: {resolved}/{len(records)}")

    print(
        f"Resolve rate: "
        f"{resolved / len(records) * 100:.2f}%"
    )

    print(
        f"Regressions: {regressions}/{len(checked)}"
    )

    print(f"Recorded tokens: {tokens}")
    print(f"Average CLI time: {average_time:.2f}s")

    reports = Path("eval/reports")
    reports.mkdir(parents=True, exist_ok=True)

    report_path = reports / (
        f"repair_results_{args.task}.json"
        if args.task
        else "repair_results.json"
    )

    report_path.write_text(
        json.dumps(records, indent=2),
        encoding="utf-8",
    )

    print(f"\nReport saved: {report_path}")

    return 0 if resolved == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
"""Inspect a SWE-bench Lite issue without exposing its solution."""

import argparse
import json

from pathlib import Path

from datasets import load_dataset


ROOT = Path(__file__).resolve().parent


def parse_list(value):
    if isinstance(value, list):
        return value

    if isinstance(value, str):
        return json.loads(value)

    return []


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--task",
        default="pallets__flask-4045",
    )

    args = parser.parse_args()

    dataset = load_dataset(
        "princeton-nlp/SWE-bench_Lite",
        split="test",
    )

    row = next(
        (
            item for item in dataset
            if item["instance_id"] == args.task
        ),
        None,
    )

    if row is None:
        raise ValueError(f"Unknown task: {args.task}")

    failure_tests = parse_list(
        row["FAIL_TO_PASS"]
    )

    regression_tests = parse_list(
        row["PASS_TO_PASS"]
    )

    print("=" * 65)
    print("SWE-BENCH TASK INSPECTION")
    print("=" * 65)

    print("Task:", row["instance_id"])
    print("Repository:", row["repo"])
    print("Version:", row["version"])
    print("Base commit:", row["base_commit"])

    print("\n" + "=" * 65)
    print("ORIGINAL ISSUE")
    print("=" * 65)

    print(row["problem_statement"])

    print("\n" + "=" * 65)
    print("FAILURE TESTS")
    print("=" * 65)

    for test in failure_tests:
        print("-", test)

    print("\n" + "=" * 65)
    print("REGRESSION TESTS")
    print("=" * 65)

    print("Total:", len(regression_tests))

    for test in regression_tests[:5]:
        print("-", test)

    task_dir = ROOT / "tasks"

    task_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    task = {
        "instance_id": row["instance_id"],
        "repo": row["repo"],
        "base_commit": row["base_commit"],
        "version": row["version"],
        "problem_statement": row["problem_statement"],
    }

    output = task_dir / f"{args.task}.json"

    output.write_text(
        json.dumps(
            task,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\nTask saved:", output)


if __name__ == "__main__":
    main()
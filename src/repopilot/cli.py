"""Command-line interface for RepoPilot."""

from __future__ import annotations

import argparse
import sys
import time

from pathlib import Path

from repopilot.llm.provider import build_live_router
from repopilot.orchestrator.state import AgentState
from repopilot.runtime import build_orchestrator
from repopilot.sandbox.runner import DockerSandboxRunner


def run_fix(args: argparse.Namespace) -> int:
    root = Path(args.repo).resolve()

    if not root.is_dir():
        print("Error: Repository directory does not exist.")
        return 1

    if not args.issue.strip():
        print("Error: Issue description cannot be empty.")
        return 1

    runner = DockerSandboxRunner(
        allow_local_fallback=False,
    )

    if not runner.is_docker_available():
        print("Error: Docker is unavailable.")
        return 1

    print("=" * 60)
    print("RepoPilot — AI Repository Repair")
    print("=" * 60)

    print(f"Repository: {root}")
    print(f"Issue: {args.issue}")
    print("Sandbox: Docker")
    print("Mode: Generate and verify patch")
    print()

    router = build_live_router()

    print("[1/3] Indexing repository...")

    app = build_orchestrator(
        root,
        router,
        trusted_local=False,
        sandbox_runner=runner,
    )

    print("[2/3] Running repair pipeline...")

    start = time.perf_counter()

    result = app.invoke(
        AgentState(task_input=args.issue)
    )

    elapsed = time.perf_counter() - start

    answer = result.final_answer

    if answer is None:
        print("Error: Pipeline returned no answer.")
        return 1

    report = answer.test_report
    verdict = answer.verification_verdict

    print("[3/3] Processing verification results...")

    print("\n" + "=" * 60)
    print("TASK GRAPH")
    print("=" * 60)

    for node in result.task_graph:
        print(
            f"{node.assigned_agent or 'unknown':<15}"
            f"{node.status:<15}"
            f"{node.description}"
        )

    print("\n" + "=" * 60)
    print("EXECUTION SUMMARY")
    print("=" * 60)

    print(f"Evidence retrieved: {len(result.collected_evidence)}")
    print(f"Impacted tests: {len(result.impact_set)}")
    print(f"Tests executed: {report.total_run}")
    print(f"Tests passed: {report.passed}")
    print(f"Full suite: {report.ran_full_suite}")
    print(f"Network isolated: {report.network_isolated}")
    print(f"Reflection loops: {result.loop_count}")
    print(f"LLM calls: {len(router.call_history)}")
    print(f"Tokens: {result.tokens_used}")
    print(f"Tool calls: {result.tool_calls}")
    print(f"Pipeline time: {elapsed:.2f}s")

    if verdict:
        print(f"Approved: {verdict.approved}")
        print(f"Reasoning: {verdict.reasoning}")

    success = bool(
        verdict
        and verdict.approved
        and verdict.executable_checks_passed
        and report.passed
        and report.ran_full_suite
        and report.network_isolated
        and report.total_run > 0
        and answer.diffs
    )

    if not success:
        print("\nREPAIR REJECTED")

        if report.error_logs:
            print(report.error_logs[:3000])

        return 2

    print("\n" + "=" * 60)
    print("VERIFIED PATCH")
    print("=" * 60)

    patch_text = ""

    for patch in answer.diffs:
        print(patch.diff)
        patch_text += patch.diff.rstrip("\n") + "\n"

    if args.output:
        output = Path(args.output).resolve()

        if output.is_relative_to(root):
            print("Error: Save the patch outside the target repository.")
            return 1

        if output.suffix.lower() not in {".patch", ".diff"}:
            print("Error: Output must be a .patch or .diff file.")
            return 1

        output.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with output.open(
            "x",
            encoding="utf-8",
            newline="\n",
        ) as file:
            file.write(patch_text)

        print(f"\nPatch saved to: {output}")

    print("\nREPAIR VERIFIED")
    print("Original repository unchanged.")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="repopilot",
        description="AI-powered repository repair assistant",
    )

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(
            encoding="utf-8",
            errors="replace",
        )
    
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(
            encoding="utf-8",
            errors="replace",
        )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    fix = subparsers.add_parser(
        "fix",
        help="Generate and verify a repair patch",
    )

    fix.add_argument(
        "--repo",
        required=True,
        help="Path to a local Python repository",
    )

    fix.add_argument(
        "--issue",
        required=True,
        help="Description of the bug",
    )

    fix.add_argument(
        "--output",
        default=None,
        help="Save the verified unified diff to a new file",
    )

    fix.set_defaults(func=run_fix)

    args = parser.parse_args()

    try:
        return args.func(args)

    except KeyboardInterrupt:
        print("\nExecution cancelled.")
        return 130

    except Exception as exc:
        print(
            f"\nError: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
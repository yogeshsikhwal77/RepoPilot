from pathlib import Path
from time import perf_counter

from repopilot.llm.provider import build_live_router
from repopilot.orchestrator.state import AgentState
from repopilot.runtime import build_orchestrator
from repopilot.sandbox.runner import DockerSandboxRunner


class RepairExecutionError(RuntimeError):
    pass


def execute_repair(
    repo_path: Path,
    issue: str,
) -> dict:
    started = perf_counter()

    runner = DockerSandboxRunner(
        allow_local_fallback=False,
    )

    if not runner.is_docker_available():
        raise RepairExecutionError(
            "Docker is unavailable. Start Docker Desktop."
        )

    router = build_live_router()

    orchestrator = build_orchestrator(
        repo_path,
        router,
        trusted_local=False,
        sandbox_runner=runner,
    )

    result = orchestrator.invoke(
        AgentState(task_input=issue)
    )

    elapsed = perf_counter() - started

    answer = result.final_answer

    if answer is None:
        raise RepairExecutionError(
            "Repair pipeline returned no final answer."
        )

    report = answer.test_report
    verdict = answer.verification_verdict

    if report is None:
        raise RepairExecutionError(
            "Repair pipeline returned no test report."
        )

    patch_text = "".join(
        patch.diff.rstrip("\n") + "\n"
        for patch in (answer.diffs or [])
    )

    approved = bool(
        verdict
        and verdict.approved
        and verdict.executable_checks_passed
        and report.passed
        and report.ran_full_suite
        and report.network_isolated
        and report.total_run > 0
        and patch_text.strip()
    )

    return {
        "status": "verified" if approved else "rejected",
        "tokens_used": result.tokens_used,
        "tool_calls": result.tool_calls,
        "llm_calls": len(router.call_history),
        "reflection_loops": result.loop_count,
        "tests_executed": report.total_run,
        "tests_passed": report.passed,
        "network_isolated": report.network_isolated,
        "full_suite": report.ran_full_suite,
        "execution_time": round(elapsed, 3),
        "patch": patch_text if approved else None,
        "verification_reason": (
            verdict.reasoning
            if verdict
            else "Verification verdict unavailable."
        ),
    }
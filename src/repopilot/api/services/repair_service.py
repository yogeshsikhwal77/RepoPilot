from pathlib import Path
from time import perf_counter

from repopilot.llm.provider import build_live_router
from repopilot.orchestrator.state import AgentState
from repopilot.runtime import build_orchestrator
from repopilot.sandbox.runner import DockerSandboxRunner

from repopilot.api.services.instrumentation import (
    instrument_orchestrator,
    publish_pipeline_event,
)


class RepairExecutionError(RuntimeError):
    pass


def execute_repair(
    repo_path: Path,
    issue: str,
) -> dict:
    started = perf_counter()

    # 1. Validate Docker sandbox
    runner = DockerSandboxRunner(
        allow_local_fallback=False,
    )

    if not runner.is_docker_available():
        raise RepairExecutionError(
            "Docker is unavailable. Start Docker Desktop."
        )

    publish_pipeline_event(
        "docker_ready",
        "Docker sandbox is available",
    )

    # 2. Initialize live LLM router
    router = build_live_router()

    publish_pipeline_event(
        "llm_ready",
        "LLM router initialized successfully",
    )

    # 3. Build repository index
    publish_pipeline_event(
        "indexing_started",
        "Building repository index",
    )

    orchestrator = build_orchestrator(
        repo_path,
        router,
        trusted_local=False,
        sandbox_runner=runner,
    )

    publish_pipeline_event(
        "indexing_completed",
        "Repository index built successfully",
    )

    # 4. Connect live agent events
    instrument_orchestrator(orchestrator)

    publish_pipeline_event(
        "agents_ready",
        "Agent instrumentation initialized",
    )

    # 5. Execute repair pipeline
    result = orchestrator.invoke(
        AgentState(task_input=issue)
    )

    elapsed = perf_counter() - started

    # 6. Validate final answer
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

    # 7. Collect generated patches
    patch_text = "".join(
        patch.diff.rstrip("\n") + "\n"
        for patch in (answer.diffs or [])
    )

    # 8. Enforce strict verification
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

    # 9. Return execution metrics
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
from __future__ import annotations

import logging

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import Any

from repopilot.api.services.events import emit_event


logger = logging.getLogger(__name__)


_event_context: ContextVar = ContextVar(
    "repopilot_event_context",
    default=None,
)


AGENT_MESSAGES = {
    "planner": "Analyzing issue and creating repair plan",
    "retriever": "Searching repository for relevant code",
    "navigator": "Analyzing dependencies and impacted tests",
    "coder": "Generating candidate repair patch",
    "tester": "Executing tests inside Docker sandbox",
    "reflector": "Analyzing failure and preparing retry",
    "verifier": "Verifying patch correctness",
}


@contextmanager
def event_context(session_factory, job_id: str):
    token = _event_context.set(
        (session_factory, job_id)
    )

    try:
        yield
    finally:
        _event_context.reset(token)


def publish(
    context,
    agent: str,
    event_type: str,
    message: str,
    tokens_used: int = 0,
    tool_calls: int = 0,
):
    if context is None:
        return

    session_factory, job_id = context

    try:
        emit_event(
            session_factory=session_factory,
            job_id=job_id,
            agent=agent,
            event_type=event_type,
            message=message,
            tokens_used=tokens_used,
            tool_calls=tool_calls,
        )

    except Exception as exc:
        logger.warning(
            "Event persistence failed for %s: %s",
            agent,
            type(exc).__name__,
        )


def publish_pipeline_event(
    event_type: str,
    message: str,
):
    publish(
        _event_context.get(),
        "pipeline",
        event_type,
        message,
    )


def summarize_result(
    agent: str,
    result: Any,
) -> tuple[str, str]:
    if not isinstance(result, dict):
        return (
            "agent_completed",
            f"{agent.title()} completed",
        )

    if agent == "planner":
        tasks = result.get("task_graph") or []

        return (
            "agent_completed",
            f"Created {len(tasks)} repair tasks",
        )

    if agent == "retriever":
        evidence = result.get("collected_evidence") or []

        return (
            "agent_completed",
            f"Retrieved {len(evidence)} evidence items",
        )

    if agent == "navigator":
        return (
            "agent_completed",
            "Dependency analysis completed",
        )

    if agent == "coder":
        patches = result.get("draft_patches") or []

        if not patches:
            return (
                "agent_failed",
                "No candidate patch generated",
            )

        return (
            "agent_completed",
            f"Generated {len(patches)} candidate patches",
        )

    if agent == "tester":
        report = result.get("current_test_report")

        if report is None:
            return (
                "agent_failed",
                "Test report unavailable",
            )

        count = getattr(report, "total_run", 0)
        passed = getattr(report, "passed", False)

        if passed and count > 0:
            return (
                "agent_completed",
                f"{count} tests passed",
            )

        return (
            "agent_failed",
            f"Test execution unsuccessful. Tests run: {count}",
        )

    if agent == "reflector":
        return (
            "agent_completed",
            "Failure analysis completed",
        )

    if agent == "verifier":
        verdict = result.get("verification_verdict")

        approved = bool(
            verdict
            and getattr(verdict, "approved", False)
            and getattr(
                verdict,
                "executable_checks_passed",
                False,
            )
        )

        if approved:
            return (
                "agent_completed",
                "Verifier approved the candidate patch",
            )

        return (
            "agent_failed",
            "Verifier rejected the candidate patch",
        )

    return (
        "agent_completed",
        f"{agent.title()} completed",
    )


def instrument_agent(
    agent,
    name: str,
    context,
):
    if agent is None or context is None:
        return

    original_run = getattr(agent, "run", None)

    if not callable(original_run):
        return

    if getattr(original_run, "_repopilot_instrumented", False):
        return

    @wraps(original_run)
    def wrapped_run(*args, **kwargs):
        publish(
            context,
            name,
            "agent_started",
            AGENT_MESSAGES.get(
                name,
                f"Running {name}",
            ),
        )

        try:
            result = original_run(*args, **kwargs)

        except Exception as exc:
            publish(
                context,
                name,
                "agent_failed",
                f"{name.title()} failed ({type(exc).__name__})",
            )

            raise

        try:
            event_type, message = summarize_result(
                name,
                result,
            )

            tokens = 0
            tools = 0

            if isinstance(result, dict):
                tokens = int(
                    result.get("tokens_used", 0) or 0
                )

                tools = int(
                    result.get("tool_calls", 0) or 0
                )

            publish(
                context,
                name,
                event_type,
                message,
                tokens_used=tokens,
                tool_calls=tools,
            )

        except Exception as exc:
            logger.warning(
                "Could not summarize %s event: %s",
                name,
                type(exc).__name__,
            )

        return result

    wrapped_run._repopilot_instrumented = True

    agent.run = wrapped_run


def instrument_orchestrator(orchestrator):
    context = _event_context.get()

    if context is None:
        return orchestrator

    for name in (
        "planner",
        "coder",
        "tester",
        "reflector",
        "verifier",
    ):
        instrument_agent(
            getattr(orchestrator, name, None),
            name,
            context,
        )

    scheduler = getattr(
        orchestrator,
        "scheduler",
        None,
    )

    if scheduler is not None:
        for name in ("retriever", "navigator"):
            instrument_agent(
                getattr(scheduler, name, None),
                name,
                context,
            )

    return orchestrator
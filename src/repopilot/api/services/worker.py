import logging
from pathlib import Path
from time import perf_counter

from sqlalchemy import update

from repopilot.api.models import RepairJob, utc_now
from repopilot.api.services.repair_service import (
    RepairExecutionError,
    execute_repair,
)
from repopilot.api.services.instrumentation import (
    event_context,
    publish_pipeline_event,
)


logger = logging.getLogger(__name__)


def run_repair_job(
    session_factory,
    job_id: str,
    repo_path: Path,
) -> None:
    started = perf_counter()

    try:
        with session_factory() as session:
            claimed = session.execute(
                update(RepairJob)
                .where(
                    RepairJob.id == job_id,
                    RepairJob.status == "queued",
                )
                .values(
                    status="running",
                    started_at=utc_now(),
                )
            )

            session.commit()

            if claimed.rowcount != 1:
                return

            job = session.get(RepairJob, job_id)

            if job is None:
                return

            issue = job.issue

        with event_context(session_factory, job_id):
            publish_pipeline_event(
                "pipeline_started",
                "Repair pipeline started",
            )

            try:
                result = execute_repair(
                    repo_path=repo_path,
                    issue=issue,
                )

            except Exception:
                publish_pipeline_event(
                    "pipeline_failed",
                    "Repair pipeline failed",
                )
                raise

            publish_pipeline_event(
                "pipeline_completed",
                f"Repair pipeline finished: {result['status']}",
            )

        with session_factory() as session:
            session.execute(
                update(RepairJob)
                .where(
                    RepairJob.id == job_id,
                    RepairJob.status == "running",
                )
                .values(
                    **result,
                    current_agent=None,
                    completed_at=utc_now(),
                )
            )

            session.commit()

    except Exception as exc:
        logger.exception(
            "Repair job %s failed with %s",
            job_id,
            type(exc).__name__,
        )

        if isinstance(exc, RepairExecutionError):
            message = str(exc)
        else:
            message = (
                f"Repair execution failed "
                f"({type(exc).__name__})."
            )

        with session_factory() as session:
            session.execute(
                update(RepairJob)
                .where(
                    RepairJob.id == job_id,
                    RepairJob.status.in_(
                        ["queued", "running"]
                    ),
                )
                .values(
                    status="failed",
                    current_agent=None,
                    error_message=message,
                    execution_time=round(
                        perf_counter() - started,
                        3,
                    ),
                    completed_at=utc_now(),
                )
            )

            session.commit()
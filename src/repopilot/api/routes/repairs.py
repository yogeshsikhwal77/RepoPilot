from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select

from repopilot.api.models import ArchivedRepair, RepairJob
from repopilot.api.schemas import (
    DashboardStats,
    RepairDetail,
    RepairStatus,
    RepairSummary,
)

from repopilot.api.schemas import (
    RepairAccepted,
    RepairCreate,
)

from repopilot.api.services.folders import pick_project, resolve_project
from repopilot.api.services.repositories import (
    list_repositories,
    resolve_repository,
)

from repopilot.api.services.worker import run_repair_job

from repopilot.api.models import utc_now


router = APIRouter(tags=["Repairs"])


@router.get(
    "/repairs",
    response_model=list[RepairSummary],
)
def list_repairs(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: RepairStatus | None = None,
    projects: bool = False,
    archived: bool | None = None,
    exclude_demo: bool = False,
):
    with request.app.state.session_factory() as session:
        statement = select(RepairJob)

        if archived is not None:
            is_archived = RepairJob.id.in_(select(ArchivedRepair.job_id))
            statement = statement.where(is_archived if archived else ~is_archived)
        if exclude_demo:
            statement = statement.where(RepairJob.repo_name != "demo_repo")
        if projects:
            statement = statement.where(
                RepairJob.repo_name != "demo_repo",
                RepairJob.status.in_(("verified", "queued", "running")),
            )

        if status is not None:
            statement = statement.where(
                RepairJob.status == status
            )

        statement = (
            statement
            .order_by(
                RepairJob.created_at.desc(),
                RepairJob.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        jobs = session.scalars(statement).all()

        return [
            RepairSummary.model_validate(job)
            for job in jobs
        ]


@router.get(
    "/repairs/{job_id}",
    response_model=RepairDetail,
)
def get_repair(
    job_id: UUID,
    request: Request,
):
    with request.app.state.session_factory() as session:
        job = session.get(RepairJob, str(job_id))

        if job is None:
            raise HTTPException(
                status_code=404,
                detail="Repair job not found",
            )

        return RepairDetail.model_validate(job)


@router.post("/repairs/{job_id}/archive")
def archive_repair(job_id: UUID, archived: bool, request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in {
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:8000", "http://127.0.0.1:8000",
    }:
        raise HTTPException(403, "Origin is not allowed")
    with request.app.state.session_factory() as session:
        job = session.get(RepairJob, str(job_id))
        if job is None:
            raise HTTPException(404, "Repair job not found")
        if job.status in {"queued", "running"}:
            raise HTTPException(409, "Wait until the repair finishes.")
        marker = session.get(ArchivedRepair, job.id)
        if archived and marker is None:
            session.merge(ArchivedRepair(job_id=job.id))
        elif not archived and marker is not None:
            session.delete(marker)
        session.commit()
    return {"archived": archived}


@router.get(
    "/dashboard/stats",
    response_model=DashboardStats,
)
def dashboard_stats(request: Request, exclude_demo: bool = False):
    # Archiving changes list visibility only, never measured performance.
    scope = RepairJob.repo_name != "demo_repo" if exclude_demo else True
    with request.app.state.session_factory() as session:
        rows = session.execute(
            select(
                RepairJob.status,
                func.count(RepairJob.id),
            ).where(scope).group_by(RepairJob.status)
        ).all()

        counts = {
            status: count
            for status, count in rows
        }

        total = sum(counts.values())

        verified = counts.get("verified", 0)
        rejected = counts.get("rejected", 0)
        failed = counts.get("failed", 0)

        completed = verified + rejected + failed

        success_rate = (
            round(verified / completed * 100, 2)
            if completed
            else None
        )

        total_tokens = session.scalar(
            select(
                func.coalesce(
                    func.sum(RepairJob.tokens_used),
                    0,
                )
            ).where(scope)
        )

        average_time = session.scalar(
            select(
                func.avg(RepairJob.execution_time)
            ).where(
                scope,
                RepairJob.status.in_(
                    ["verified", "rejected", "failed"]
                )
            )
        )

        return DashboardStats(
            total_repairs=total,
            verified_repairs=verified,
            rejected_repairs=rejected,
            failed_repairs=failed,
            running_repairs=counts.get("running", 0),
            queued_repairs=counts.get("queued", 0),
            cancelled_repairs=counts.get("cancelled", 0),
            success_rate=success_rate,
            total_tokens=total_tokens or 0,
            average_execution_time=(
                round(average_time, 2)
                if average_time is not None
                else None
            ),
        )


@router.post("/repositories/pick")
def pick_repository(request: Request):
    return pick_project(request)


@router.get("/repositories")
def get_repositories():
    return list_repositories()


@router.post(
    "/repairs",
    response_model=RepairAccepted,
    status_code=202,
)
def create_repair(
    payload: RepairCreate,
    request: Request,
):
    origin = request.headers.get("origin")

    if origin and origin not in {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    }:
        raise HTTPException(
            status_code=403,
            detail="Origin is not allowed",
        )

    try:
        if payload.folder_token:
            repo_path = resolve_project(request, payload.folder_token, payload.repo_name)
        else:
            repo_path = resolve_repository(payload.repo_name)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from None

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from None

    slots = request.app.state.job_slots

    if not slots.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Repair queue is full",
        )

    session_factory = request.app.state.session_factory
    executor = request.app.state.executor

    job_id = None

    try:
        with session_factory() as session:
            job = RepairJob(
                repo_name=payload.repo_name,
                issue=payload.issue,
                status="queued",
            )

            session.add(job)
            session.commit()

            job_id = job.id

        future = executor.submit(
            run_repair_job,
            session_factory,
            job_id,
            repo_path,
        )

    except Exception:
        slots.release()

        if job_id is not None:
            with session_factory() as session:
                job = session.get(RepairJob, job_id)

                if job is not None:
                    job.status = "failed"
                    job.error_message = (
                        "Unable to schedule repair"
                    )
                    job.completed_at = utc_now()
                    session.commit()

        raise HTTPException(
            status_code=503,
            detail="Unable to schedule repair",
        ) from None

    future.add_done_callback(
        lambda _: slots.release()
    )

    return RepairAccepted(
        id=job_id,
        status="queued",
        message="Repair job submitted successfully.",
    )
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select

from repopilot.api.models import RepairJob
from repopilot.api.schemas import (
    DashboardStats,
    RepairDetail,
    RepairStatus,
    RepairSummary,
)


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
):
    with request.app.state.session_factory() as session:
        statement = select(RepairJob)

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


@router.get(
    "/dashboard/stats",
    response_model=DashboardStats,
)
def dashboard_stats(request: Request):
    with request.app.state.session_factory() as session:
        rows = session.execute(
            select(
                RepairJob.status,
                func.count(RepairJob.id),
            ).group_by(RepairJob.status)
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
            )
        )

        average_time = session.scalar(
            select(
                func.avg(RepairJob.execution_time)
            ).where(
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
from sqlalchemy import select

from repopilot.api.models import RepairEvent, RepairJob


def emit_event(
    session_factory,
    job_id: str,
    agent: str,
    event_type: str,
    message: str,
    tokens_used: int = 0,
    tool_calls: int = 0,
) -> int:
    with session_factory() as session:
        job = session.get(RepairJob, job_id)

        if job is None:
            raise ValueError("Repair job not found")

        event = RepairEvent(
            job_id=job_id,
            agent=agent,
            event_type=event_type,
            message=message,
            tokens_used=tokens_used,
            tool_calls=tool_calls,
        )

        if event_type == "agent_started":
            job.current_agent = agent

        elif event_type in {
            "agent_completed",
            "agent_failed",
        }:
            if job.current_agent == agent:
                job.current_agent = None

        session.add(event)
        session.commit()

        return event.id


def get_events(
    session_factory,
    job_id: str,
    after_id: int = 0,
    limit: int = 100,
) -> list[dict]:
    with session_factory() as session:
        statement = (
            select(RepairEvent)
            .where(
                RepairEvent.job_id == job_id,
                RepairEvent.id > after_id,
            )
            .order_by(RepairEvent.id.asc())
            .limit(limit)
        )

        events = session.scalars(statement).all()

        return [
            {
                "id": event.id,
                "job_id": event.job_id,
                "agent": event.agent,
                "event_type": event.event_type,
                "message": event.message,
                "tokens_used": event.tokens_used,
                "tool_calls": event.tool_calls,
                "created_at": (
                    event.created_at.isoformat() + "Z"
                ),
            }
            for event in events
        ]


def get_job_status(
    session_factory,
    job_id: str,
) -> str | None:
    with session_factory() as session:
        return session.scalar(
            select(RepairJob.status).where(
                RepairJob.id == job_id
            )
        )
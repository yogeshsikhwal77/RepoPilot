from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import ForeignKey

from repopilot.api.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RepairJob(Base):
    __tablename__ = "repair_jobs"

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('queued', 'running', 'verified', "
            "'rejected', 'failed', 'cancelled')",
            name="valid_repair_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    repo_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    issue: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        default="queued",
        index=True,
    )

    current_agent: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    tokens_used: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    tool_calls: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    llm_calls: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    reflection_loops: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    tests_executed: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    tests_passed: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    network_isolated: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    full_suite: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    execution_time: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    patch: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    verification_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        index=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )


class RepairEvent(Base):
    __tablename__ = "repair_events"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    job_id: Mapped[str] = mapped_column(
        ForeignKey("repair_jobs.id"),
        index=True,
        nullable=False,
    )

    agent: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    tokens_used: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    tool_calls: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        index=True,
    )


class ArchivedRepair(Base):
    __tablename__ = "archived_repairs"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("repair_jobs.id", ondelete="CASCADE"), primary_key=True
    )

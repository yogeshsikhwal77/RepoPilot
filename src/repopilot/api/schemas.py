from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict,Field, field_validator


RepairStatus = Literal[
    "queued",
    "running",
    "verified",
    "rejected",
    "failed",
    "cancelled",
]


class HealthResponse(BaseModel):
    status: str
    database: str
    version: str


class RepairSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repo_name: str
    issue: str
    status: RepairStatus
    current_agent: str | None

    tokens_used: int
    tool_calls: int
    llm_calls: int
    reflection_loops: int

    tests_executed: int
    tests_passed: bool | None
    network_isolated: bool | None
    full_suite: bool | None

    execution_time: float | None

    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    @field_validator(
        "created_at",
        "started_at",
        "completed_at",
    )
    @classmethod
    def ensure_utc(cls, value):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class RepairDetail(RepairSummary):
    patch: str | None
    verification_reason: str | None
    error_message: str | None


class DashboardStats(BaseModel):
    total_repairs: int
    verified_repairs: int
    rejected_repairs: int
    failed_repairs: int
    running_repairs: int
    queued_repairs: int
    cancelled_repairs: int

    success_rate: float | None
    total_tokens: int
    average_execution_time: float | None


class RepairCreate(BaseModel):
    folder_token: str | None = Field(default=None, min_length=1, max_length=100)

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    repo_name: str = Field(
        min_length=1,
        max_length=255,
    )

    issue: str = Field(
        min_length=5,
        max_length=10000,
    )


class RepairAccepted(BaseModel):
    id: str
    status: RepairStatus
    message: str
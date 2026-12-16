import asyncio
import json
from time import monotonic
from uuid import UUID

from fastapi import (
    APIRouter,
    Header,
    HTTPException,
    Query,
    Request,
)
from fastapi.responses import StreamingResponse

from repopilot.api.services.events import (
    get_events,
    get_job_status,
)


router = APIRouter(tags=["Live Events"])

TERMINAL_STATUSES = {
    "verified",
    "rejected",
    "failed",
    "cancelled",
}


@router.get("/repairs/{job_id}/events")
def event_history(
    job_id: UUID,
    request: Request,
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
):
    factory = request.app.state.session_factory
    job = str(job_id)

    if get_job_status(factory, job) is None:
        raise HTTPException(
            status_code=404,
            detail="Repair job not found",
        )

    return get_events(
        factory,
        job,
        after_id=after_id,
        limit=limit,
    )


@router.get("/repairs/{job_id}/stream")
async def stream_events(
    job_id: UUID,
    request: Request,
    after_id: int = Query(default=0, ge=0),
    last_event_id: int | None = Header(
        default=None,
        alias="Last-Event-ID",
        ge=0,
    ),
):
    factory = request.app.state.session_factory
    job = str(job_id)

    status = await asyncio.to_thread(
        get_job_status,
        factory,
        job,
    )

    if status is None:
        raise HTTPException(
            status_code=404,
            detail="Repair job not found",
        )

    cursor = max(
        after_id,
        last_event_id or 0,
    )

    async def generate():
        nonlocal cursor

        heartbeat = monotonic()

        yield "retry: 3000\n\n"

        while True:
            if await request.is_disconnected():
                break

            status = await asyncio.to_thread(
                get_job_status,
                factory,
                job,
            )

            events = await asyncio.to_thread(
                get_events,
                factory,
                job,
                cursor,
                100,
            )

            for event in events:
                cursor = event["id"]

                payload = json.dumps(
                    event,
                    ensure_ascii=False,
                )

                yield (
                    f"id: {cursor}\n"
                    "event: agent_event\n"
                    f"data: {payload}\n\n"
                )

            if len(events) == 100:
                continue

            if status in TERMINAL_STATUSES or status is None:
                payload = json.dumps({
                    "job_id": job,
                    "status": status,
                })

                yield (
                    "event: complete\n"
                    f"data: {payload}\n\n"
                )

                break

            if monotonic() - heartbeat >= 15:
                yield ": heartbeat\n\n"
                heartbeat = monotonic()

            await asyncio.sleep(0.5)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
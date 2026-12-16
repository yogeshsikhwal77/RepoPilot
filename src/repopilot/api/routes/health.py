from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from repopilot.api.schemas import HealthResponse


router = APIRouter(tags=["System"])


@router.get(
    "/health",
    response_model=HealthResponse,
)
def health(request: Request):
    try:
        with request.app.state.session_factory() as session:
            session.execute(text("SELECT 1"))

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        ) from None

    return HealthResponse(
        status="healthy",
        database="connected",
        version=request.app.version,
    )
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from repopilot.api.database import Base, create_database
from repopilot.api.routes.health import router as health_router
from repopilot.api.routes.repairs import router as repairs_router


DEFAULT_DB_PATH = (
    Path.home()
    / ".repopilot"
    / "repopilot.db"
)


def create_app(
    db_path: Path | None = None,
) -> FastAPI:
    database_path = (
        db_path
        if db_path is not None
        else DEFAULT_DB_PATH
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, session_factory = create_database(
            database_path
        )

        try:
            Base.metadata.create_all(bind=engine)

            app.state.engine = engine
            app.state.session_factory = session_factory

            yield

        finally:
            engine.dispose()

    application = FastAPI(
        title="RepoPilot API",
        description=(
            "Local API for autonomous repository repair "
            "and verification."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[
            "localhost",
            "127.0.0.1",
        ],
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    application.include_router(
        health_router,
        prefix="/api",
    )

    application.include_router(
        repairs_router,
        prefix="/api",
    )

    @application.get("/", tags=["System"])
    def root():
        return {
            "name": "RepoPilot",
            "version": application.version,
            "status": "running",
            "docs": "/docs",
            "health": "/api/health",
        }

    return application


app = create_app()
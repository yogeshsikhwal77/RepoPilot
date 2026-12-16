from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import update
from starlette.middleware.trustedhost import TrustedHostMiddleware

from repopilot.api.database import Base, create_database
from repopilot.api.models import RepairJob, utc_now

from repopilot.api.routes.health import router as health_router
from repopilot.api.routes.repairs import router as repairs_router
from repopilot.api.routes.events import router as events_router
from repopilot.api.routes.benchmarks import router as benchmarks_router


DEFAULT_DB_PATH = (
    Path.home()
    / ".repopilot"
    / "repopilot.db"
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_FRONTEND_DIR = (
    PROJECT_ROOT
    / "frontend"
    / "dist"
)


def create_app(
    db_path: Path | None = None,
    *,
    frontend_dir: Path | None = None,
) -> FastAPI:

    database_path = (
        db_path
        if db_path is not None
        else DEFAULT_DB_PATH
    )

    dist = (
        frontend_dir
        if frontend_dir is not None
        else DEFAULT_FRONTEND_DIR
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, session_factory = create_database(
            database_path
        )

        executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="repopilot-repair",
        )

        try:
            Base.metadata.create_all(bind=engine)

            app.state.engine = engine
            app.state.session_factory = session_factory
            app.state.executor = executor

            app.state.job_slots = BoundedSemaphore(5)

            # Recover interrupted jobs after server restart.
            with session_factory() as session:
                session.execute(
                    update(RepairJob)
                    .where(
                        RepairJob.status.in_(
                            ["queued", "running"]
                        )
                    )
                    .values(
                        status="failed",
                        current_agent=None,
                        completed_at=utc_now(),
                        error_message=(
                            "Previous execution was interrupted "
                            "by a server restart."
                        ),
                    )
                )

                session.commit()

            yield

        finally:
            executor.shutdown(wait=True)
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

    # --------------------------------------------------
    # Middleware
    # --------------------------------------------------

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
        allow_headers=[
            "Content-Type",
            "Last-Event-ID",
        ],
    )

    # --------------------------------------------------
    # API routes
    # --------------------------------------------------

    application.include_router(
        health_router,
        prefix="/api",
    )

    application.include_router(
        repairs_router,
        prefix="/api",
    )

    application.include_router(
        events_router,
        prefix="/api",
    )

    application.include_router(
        benchmarks_router,
        prefix="/api",
    )

    # --------------------------------------------------
    # Frontend serving
    # --------------------------------------------------

    index_file = dist / "index.html"
    assets_dir = dist / "assets"

    frontend_ready = (
        index_file.is_file()
        and assets_dir.is_dir()
    )

    def serve_frontend():
        return FileResponse(
            index_file,
            media_type="text/html",
            headers={
                "Cache-Control": "no-cache",
            },
        )

    if frontend_ready:
        application.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="frontend-assets",
        )

        # Support direct navigation and browser refresh
        # for React Router pages.
        for route in (
            "/history",
            "/benchmarks",
            "/settings",
            "/repairs/{repair_id}",
        ):
            application.add_api_route(
                route,
                serve_frontend,
                methods=["GET"],
                include_in_schema=False,
            )

    # --------------------------------------------------
    # Root endpoint
    # --------------------------------------------------

    @application.get("/", tags=["System"])
    def root():
        if frontend_ready:
            return serve_frontend()

        return {
            "name": "RepoPilot",
            "version": application.version,
            "status": "running",
            "docs": "/docs",
            "health": "/api/health",
        }

    return application


app = create_app()
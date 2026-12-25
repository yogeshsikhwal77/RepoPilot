from concurrent.futures import Future
from threading import BoundedSemaphore
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from repopilot.api.database import Base, create_database
from repopilot.api.models import RepairJob
from repopilot.api.routes.repairs import router
from repopilot.api.services import folders


@pytest.fixture
def desktop(tmp_path):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    engine, factory = create_database(tmp_path / "projects.db")
    Base.metadata.create_all(engine)
    app.state.session_factory = factory
    app.state.job_slots = BoundedSemaphore(1)
    app.state.executor = Mock()
    app.state.executor.submit.return_value = Future()
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1245),
                    headers={"origin": "http://localhost:8000"}) as client:
        yield client
    engine.dispose()


def test_folder_handle(desktop, tmp_path, monkeypatch):
    project = tmp_path / "My project"
    project.mkdir()
    pick = "/api/repositories/pick"
    monkeypatch.setattr(folders, "choose_directory", lambda: "")
    assert desktop.post(pick).json() is None
    assert desktop.post(pick, headers={"origin": "https://example.org"}).status_code == 403
    monkeypatch.setattr(folders, "choose_directory", lambda: str(project))
    assert desktop.post(pick).status_code == 400
    (project / "calc.py").write_text("x = 1")
    result = desktop.post(pick).json()
    assert result["name"] == project.name
    assert str(tmp_path) not in str(result)
    body = dict(repo_name=project.name, issue="Fix addition", folder_token="fake")
    assert desktop.post("/api/repairs", json=body).status_code == 400
    body["folder_token"] = result["token"]
    assert desktop.post("/api/repairs", json=body).status_code == 202
    assert desktop.app.state.executor.submit.call_args.args[-1] == project.resolve()
    monkeypatch.setattr(folders, "monotonic", lambda: float("inf"))
    assert desktop.post("/api/repairs", json=body).status_code == 400


def test_projects_filter_preserves_history(desktop):
    with desktop.app.state.session_factory() as session:
        for name, status in [("calc", "verified"), ("calc", "failed"),
                             ("calc", "rejected"), ("demo_repo", "verified"),
                             ("other", "running")]:
            session.add(RepairJob(repo_name=name, issue="Fix addition", status=status))
        session.commit()
    projects = desktop.get("/api/repairs?projects=true").json()
    assert {r["status"] for r in projects} == {"running", "verified"}
    assert all(r["repo_name"] != "demo_repo" for r in projects)
    assert len(desktop.get("/api/repairs").json()) == 5
    assert desktop.get("/api/dashboard/stats").json()["total_repairs"] == 5


def test_archive_and_demo_scope(desktop):
    with desktop.app.state.session_factory() as session:
        for name, status in [("calculator", "verified"), ("calculator", "failed"),
                             ("demo_repo", "verified"), ("calculator", "queued")]:
            session.add(RepairJob(repo_name=name, issue="Fix division", status=status,
                                  execution_time=9 if name == "demo_repo" else 2,
                                  tokens_used=10))
        session.commit()

    def stats():
        return desktop.get("/api/dashboard/stats?exclude_demo=true").json()

    baseline = stats()
    assert baseline["total_repairs"] == 3
    assert baseline["success_rate"] == 50
    assert baseline["total_tokens"] == 30
    assert baseline["average_execution_time"] == 2
    assert desktop.get("/api/dashboard/stats").json()["total_repairs"] == 4
    rows = desktop.get("/api/repairs?exclude_demo=true").json()
    assert len(rows) == 3
    urls = {r["status"]: "/api/repairs/" + r["id"] + "/archive" for r in rows}
    assert desktop.post(urls["queued"] + "?archived=true").status_code == 409
    for _ in range(2):
        assert desktop.post(urls["failed"] + "?archived=true").status_code == 200
    assert stats() == baseline
    archived = desktop.get("/api/repairs?archived=true").json()
    assert [row["status"] for row in archived] == ["failed"]
    assert len(desktop.get("/api/repairs?archived=false").json()) == 3
    assert desktop.post(urls["failed"] + "?archived=false").status_code == 200
    assert desktop.get("/api/repairs?archived=true").json() == []
    assert len(desktop.get("/api/repairs?archived=false").json()) == 4

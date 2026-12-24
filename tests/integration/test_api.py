from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from repopilot.api.main import create_app
from repopilot.api.models import RepairJob


@pytest.fixture
def client(tmp_path):
    app = create_app(
        db_path=tmp_path / "test.db"
    )

    with TestClient(
        app,
        base_url="http://localhost",
    ) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_empty_history(client):
    response = client.get("/api/repairs")

    assert response.status_code == 200
    assert response.json() == []


def test_empty_dashboard(client):
    response = client.get("/api/dashboard/stats")

    assert response.status_code == 200

    data = response.json()

    assert data["total_repairs"] == 0
    assert data["total_tokens"] == 0
    assert data["success_rate"] is None


def test_unknown_repair(client):
    response = client.get(
        f"/api/repairs/{uuid4()}"
    )

    assert response.status_code == 404


def test_invalid_repair_id(client):
    response = client.get(
        "/api/repairs/invalid-id"
    )

    assert response.status_code == 422


def test_repair_history_and_detail(client):
    with client.app.state.session_factory() as session:
        job = RepairJob(
            repo_name="demo_repo",
            issue="Fix discount calculation",
            status="verified",
            tokens_used=3000,
            tests_executed=6,
            tests_passed=True,
            network_isolated=True,
            full_suite=True,
            patch="example patch",
        )

        session.add(job)
        session.commit()

        job_id = job.id

    history = client.get("/api/repairs").json()

    assert len(history) == 1
    assert history[0]["status"] == "verified"
    assert "patch" not in history[0]

    detail = client.get(
        f"/api/repairs/{job_id}"
    ).json()

    assert detail["patch"] == "example patch"
    assert detail["tests_executed"] == 6


def test_dashboard_calculation(client):
    with client.app.state.session_factory() as session:
        session.add_all([
            RepairJob(
                repo_name="repo_a",
                issue="Bug A",
                status="verified",
                tokens_used=2000,
                execution_time=10,
            ),
            RepairJob(
                repo_name="repo_b",
                issue="Bug B",
                status="rejected",
                tokens_used=1000,
                execution_time=20,
            ),
            RepairJob(
                repo_name="repo_c",
                issue="Bug C",
                status="running",
            ),
        ])

        session.commit()

    data = client.get(
        "/api/dashboard/stats"
    ).json()

    assert data["total_repairs"] == 3
    assert data["verified_repairs"] == 1
    assert data["rejected_repairs"] == 1
    assert data["running_repairs"] == 1
    assert data["success_rate"] == 50.0
    assert data["total_tokens"] == 3000
    assert data["average_execution_time"] == 15.0


def test_status_filter(client):
    with client.app.state.session_factory() as session:
        session.add_all([
            RepairJob(
                repo_name="repo_a",
                issue="Bug A",
                status="verified",
            ),
            RepairJob(
                repo_name="repo_b",
                issue="Bug B",
                status="failed",
            ),
        ])

        session.commit()

    response = client.get(
        "/api/repairs?status=verified"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "verified"


def test_invalid_pagination(client):
    response = client.get(
        "/api/repairs?limit=500"
    )

    assert response.status_code == 422


def test_benchmark_reports(client):
    response = client.get("/api/benchmarks")

    assert response.status_code == 200

    data = response.json()

    assert len(data["retrieval"]) == 4

    assert len(data["synthetic"]) == 5
    assert all(row["resolved"] for row in data["synthetic"])

    rows = data["independent"]
    assert len(rows) == 12
    assert len({row["instance"] for row in rows}) == 12
    resolved = {row["instance"] for row in rows if row["resolved"]}
    generated = {row["instance"] for row in rows if row["generated"]}
    assert resolved == generated == {
        "django__django-13230",
        "django__django-13447",
        "django__django-13660",
    }

    assert [
        row["resolved"]
        for row in data["feedback"]
    ] == [False, True]


def test_missing_benchmark_reports(client, monkeypatch, tmp_path):
    from repopilot.api.routes import benchmarks

    monkeypatch.setattr(
        benchmarks,
        "REPORTS_DIR",
        tmp_path,
    )

    response = client.get("/api/benchmarks")

    assert response.status_code == 503

def test_production_frontend(tmp_path):
    dist = tmp_path / "dist"
    assets = dist / "assets"

    assets.mkdir(parents=True)

    (dist / "index.html").write_text(
        "<html>RepoPilot dashboard</html>",
        encoding="utf-8",
    )

    (assets / "app.js").write_text(
        "console.log('RepoPilot')",
        encoding="utf-8",
    )

    application = create_app(
        db_path=tmp_path / "test.db",
        frontend_dir=dist,
    )

    with TestClient(
        application,
        base_url="http://localhost",
    ) as client:

        for route in (
            "/",
            "/history",
            "/benchmarks",
            "/settings",
            "/repairs/example",
        ):
            response = client.get(route)

            assert response.status_code == 200
            assert "RepoPilot dashboard" in response.text

        assert client.get("/assets/app.js").status_code == 200

        assert client.get("/api/health").json()["status"] == "healthy"

        assert client.get("/api/nonexistent").status_code == 404


def test_api_without_frontend(tmp_path):
    application = create_app(
        db_path=tmp_path / "test.db",
        frontend_dir=tmp_path / "missing",
    )

    with TestClient(
        application,
        base_url="http://localhost",
    ) as client:

        assert client.get("/").json()["name"] == "RepoPilot"
        assert client.get("/api/health").status_code == 200
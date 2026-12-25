from time import monotonic, sleep

import pytest

from fastapi.testclient import TestClient

from repopilot.api.main import create_app
from repopilot.api.services import repositories, worker
from repopilot.api.services.repair_service import (
    RepairExecutionError,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    repo = tmp_path / "demo_repo"
    repo.mkdir()

    monkeypatch.setattr(
        repositories,
        "ALLOWED_REPOSITORIES",
        {"demo_repo": repo},
    )

    monkeypatch.setattr(
        repositories,
        "WORKSPACE_ROOT",
        tmp_path / "workspaces",
    )

    app = create_app(
        db_path=tmp_path / "test.db"
    )

    with TestClient(
        app,
        base_url="http://localhost",
    ) as test_client:
        yield test_client

def successful_repair(repo_path, issue):
    return {
        "status": "verified",
        "tokens_used": 2500,
        "tool_calls": 5,
        "llm_calls": 3,
        "reflection_loops": 0,
        "tests_executed": 6,
        "tests_passed": True,
        "network_isolated": True,
        "full_suite": True,
        "execution_time": 8.5,
        "patch": "--- a/calc.py\n+++ b/calc.py\n",
        "verification_reason": "All checks passed.",
    }


def wait_for_completion(client, job_id):
    deadline = monotonic() + 10

    while monotonic() < deadline:
        response = client.get(
            f"/api/repairs/{job_id}"
        )

        assert response.status_code == 200

        result = response.json()

        if result["status"] in {
            "verified",
            "rejected",
            "failed",
            "cancelled",
        }:
            return result

        sleep(0.05)

    pytest.fail("Repair job timed out")


def test_list_repositories(client):
    response = client.get("/api/repositories")

    assert response.status_code == 200

    assert response.json() == [
        {
            "name": "demo_repo",
            "available": True,
        }
    ]


def test_unknown_repository(client):
    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "unknown",
            "issue": "Fix calculation",
        },
    )

    assert response.status_code == 400


def test_reject_path_traversal(client):
    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "../../private",
            "issue": "Fix calculation",
        },
    )

    assert response.status_code == 400


def test_reject_empty_issue(client):
    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "demo_repo",
            "issue": "    ",
        },
    )

    assert response.status_code == 422


def test_successful_repair(client, monkeypatch):
    monkeypatch.setattr(
        worker,
        "execute_repair",
        successful_repair,
    )

    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "demo_repo",
            "issue": "Fix discount calculation",
        },
    )

    assert response.status_code == 202

    job = wait_for_completion(
        client,
        response.json()["id"],
    )

    assert job["status"] == "verified"
    assert job["tokens_used"] == 2500
    assert job["tests_executed"] == 6
    assert job["patch"]
    assert job["network_isolated"] is True
    assert job["completed_at"] is not None


def test_rejected_repair(client, monkeypatch):
    def rejected(repo_path, issue):
        result = successful_repair(
            repo_path,
            issue,
        )

        result.update(
            status="rejected",
            patch=None,
            tests_passed=False,
            verification_reason="Tests failed.",
        )

        return result

    monkeypatch.setattr(
        worker,
        "execute_repair",
        rejected,
    )

    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "demo_repo",
            "issue": "Fix discount calculation",
        },
    )

    job = wait_for_completion(
        client,
        response.json()["id"],
    )

    assert job["status"] == "rejected"
    assert job["patch"] is None


def test_docker_failure(client, monkeypatch):
    def unavailable(repo_path, issue):
        raise RepairExecutionError(
            "Docker is unavailable."
        )

    monkeypatch.setattr(
        worker,
        "execute_repair",
        unavailable,
    )

    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "demo_repo",
            "issue": "Fix discount calculation",
        },
    )

    job = wait_for_completion(
        client,
        response.json()["id"],
    )

    assert job["status"] == "failed"
    assert "Docker" in job["error_message"]


def test_dashboard_updates(client, monkeypatch):
    monkeypatch.setattr(
        worker,
        "execute_repair",
        successful_repair,
    )

    response = client.post(
        "/api/repairs",
        json={
            "repo_name": "demo_repo",
            "issue": "Fix discount calculation",
        },
    )

    wait_for_completion(
        client,
        response.json()["id"],
    )

    stats = client.get(
        "/api/dashboard/stats"
    ).json()

    assert stats["total_repairs"] == 1
    assert stats["verified_repairs"] == 1
    assert stats["success_rate"] == 100.0
    assert stats["total_tokens"] == 2500

def test_workspace_discovery(client):
    root = repositories.WORKSPACE_ROOT

    (root / "calculator").mkdir(parents=True)
    (root / ".hidden").mkdir()
    (root / "notes.txt").touch()

    response = client.get("/api/repositories")

    assert response.status_code == 200

    assert response.json() == [
        {
            "name": "demo_repo",
            "available": True,
        },
        {
            "name": "calculator",
            "available": True,
        },
    ]
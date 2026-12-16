from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from repopilot.api.main import create_app
from repopilot.api.models import RepairJob
from repopilot.api.services.events import emit_event


@pytest.fixture
def client(tmp_path):
    app = create_app(
        db_path=tmp_path / "events.db"
    )

    with TestClient(
        app,
        base_url="http://localhost",
    ) as test_client:
        yield test_client


def create_job(client, status="running"):
    factory = client.app.state.session_factory

    with factory() as session:
        job = RepairJob(
            repo_name="demo_repo",
            issue="Fix calculation",
            status=status,
        )

        session.add(job)
        session.commit()

        return job.id


def test_empty_event_history(client):
    job_id = create_job(client)

    response = client.get(
        f"/api/repairs/{job_id}/events"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_event_persistence(client):
    job_id = create_job(client)

    emit_event(
        client.app.state.session_factory,
        job_id,
        "planner",
        "agent_started",
        "Planning repair",
    )

    response = client.get(
        f"/api/repairs/{job_id}/events"
    )

    events = response.json()

    assert len(events) == 1
    assert events[0]["agent"] == "planner"
    assert events[0]["event_type"] == "agent_started"


def test_current_agent_updated(client):
    job_id = create_job(client)

    emit_event(
        client.app.state.session_factory,
        job_id,
        "coder",
        "agent_started",
        "Generating patch",
    )

    job = client.get(
        f"/api/repairs/{job_id}"
    ).json()

    assert job["current_agent"] == "coder"


def test_event_ordering(client):
    job_id = create_job(client)
    factory = client.app.state.session_factory

    for agent in ["planner", "retriever", "coder"]:
        emit_event(
            factory,
            job_id,
            agent,
            "agent_started",
            f"Running {agent}",
        )

    events = client.get(
        f"/api/repairs/{job_id}/events"
    ).json()

    assert [e["agent"] for e in events] == [
        "planner",
        "retriever",
        "coder",
    ]


def test_event_cursor(client):
    job_id = create_job(client)
    factory = client.app.state.session_factory

    first = emit_event(
        factory,
        job_id,
        "planner",
        "agent_started",
        "Planning",
    )

    emit_event(
        factory,
        job_id,
        "coder",
        "agent_started",
        "Coding",
    )

    events = client.get(
        f"/api/repairs/{job_id}/events?after_id={first}"
    ).json()

    assert len(events) == 1
    assert events[0]["agent"] == "coder"


def test_unknown_job_events(client):
    response = client.get(
        f"/api/repairs/{uuid4()}/events"
    )

    assert response.status_code == 404


def test_unknown_job_stream(client):
    response = client.get(
        f"/api/repairs/{uuid4()}/stream"
    )

    assert response.status_code == 404


def test_completed_job_stream(client):
    job_id = create_job(client, "verified")

    emit_event(
        client.app.state.session_factory,
        job_id,
        "verifier",
        "agent_completed",
        "Patch verified",
        tokens_used=500,
    )

    response = client.get(
        f"/api/repairs/{job_id}/stream"
    )

    assert response.status_code == 200

    assert "text/event-stream" in (
        response.headers["content-type"]
    )

    assert "event: agent_event" in response.text
    assert "Patch verified" in response.text
    assert "event: complete" in response.text


def test_stream_reconnection(client):
    job_id = create_job(client, "verified")
    factory = client.app.state.session_factory

    first = emit_event(
        factory,
        job_id,
        "planner",
        "agent_completed",
        "Planning finished",
    )

    emit_event(
        factory,
        job_id,
        "coder",
        "agent_completed",
        "Coding finished",
    )

    response = client.get(
        f"/api/repairs/{job_id}/stream",
        headers={"Last-Event-ID": str(first)},
    )

    assert "Planning finished" not in response.text
    assert "Coding finished" in response.text
    assert "event: complete" in response.text
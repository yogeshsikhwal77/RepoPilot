from types import SimpleNamespace

import pytest

from fastapi.testclient import TestClient

from repopilot.api.main import create_app
from repopilot.api.models import RepairJob
from repopilot.api.services.instrumentation import (
    event_context,
    instrument_orchestrator,
    publish_pipeline_event,
)


@pytest.fixture
def client(tmp_path):
    app = create_app(
        db_path=tmp_path / "agents.db"
    )

    with TestClient(
        app,
        base_url="http://localhost",
    ) as test_client:
        yield test_client


@pytest.fixture
def job_id(client):
    factory = client.app.state.session_factory

    with factory() as session:
        job = RepairJob(
            repo_name="demo_repo",
            issue="Fix discount calculation",
            status="running",
        )

        session.add(job)
        session.commit()

        return job.id


class FakeAgent:
    def run(self, state):
        return {
            "tokens_used": 500,
            "tool_calls": 2,
            "draft_patches": ["patch"],
        }


class FailingAgent:
    def run(self, state):
        raise ValueError("Internal failure")


def make_orchestrator():
    return SimpleNamespace(
        planner=FakeAgent(),
        coder=FakeAgent(),
        tester=FakeAgent(),
        reflector=FakeAgent(),
        verifier=FakeAgent(),
        scheduler=SimpleNamespace(
            retriever=FakeAgent(),
            navigator=FakeAgent(),
        ),
    )


def history(client, job_id):
    return client.get(
        f"/api/repairs/{job_id}/events"
    ).json()


def test_agent_started_and_completed(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    with event_context(factory, job_id):
        instrument_orchestrator(app)
        app.coder.run(None)

    events = history(client, job_id)

    assert len(events) == 2
    assert events[0]["event_type"] == "agent_started"
    assert events[1]["event_type"] == "agent_completed"
    assert events[1]["agent"] == "coder"


def test_usage_tracking(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    with event_context(factory, job_id):
        instrument_orchestrator(app)
        app.coder.run(None)

    events = history(client, job_id)

    assert events[1]["tokens_used"] == 500
    assert events[1]["tool_calls"] == 2


def test_agent_failure_preserves_exception(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    app.coder = FailingAgent()

    with event_context(factory, job_id):
        instrument_orchestrator(app)

        with pytest.raises(ValueError):
            app.coder.run(None)

    events = history(client, job_id)

    assert events[-1]["event_type"] == "agent_failed"

    assert "Internal failure" not in events[-1]["message"]


def test_no_duplicate_instrumentation(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    with event_context(factory, job_id):
        instrument_orchestrator(app)
        instrument_orchestrator(app)

        app.coder.run(None)

    events = history(client, job_id)

    assert len(events) == 2


def test_scheduler_agents(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    with event_context(factory, job_id):
        instrument_orchestrator(app)

        app.scheduler.retriever.run(None)
        app.scheduler.navigator.run(None)

    events = history(client, job_id)

    assert len(events) == 4

    assert events[0]["agent"] == "retriever"
    assert events[2]["agent"] == "navigator"


def test_pipeline_events(client, job_id):
    factory = client.app.state.session_factory

    with event_context(factory, job_id):
        publish_pipeline_event(
            "indexing_started",
            "Building index",
        )

        publish_pipeline_event(
            "indexing_completed",
            "Index ready",
        )

    events = history(client, job_id)

    assert len(events) == 2
    assert events[0]["agent"] == "pipeline"


def test_no_context_preserves_behavior():
    app = make_orchestrator()

    instrument_orchestrator(app)

    result = app.coder.run(None)

    assert result["tokens_used"] == 500


def test_reflection_retry_events(client, job_id):
    factory = client.app.state.session_factory
    app = make_orchestrator()

    with event_context(factory, job_id):
        instrument_orchestrator(app)

        app.coder.run(None)
        app.reflector.run(None)
        app.coder.run(None)

    events = history(client, job_id)

    started = [
        event["agent"]
        for event in events
        if event["event_type"] == "agent_started"
    ]

    assert started == [
        "coder",
        "reflector",
        "coder",
    ]
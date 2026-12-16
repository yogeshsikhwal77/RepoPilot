import json
import subprocess

import pytest

from repopilot.agents.planner import PlannerAgent
from repopilot.agents.coder import CoderAgent
from repopilot.llm.client import MockLLMClient
from repopilot.llm.router import LLMRouter, RouterConfig
from repopilot.orchestrator.graph import RepoPilotOrchestrator
from repopilot.orchestrator.state import (
    AgentState,
    Citation,
    Evidence,
    TestReport,
)


def router(payload):

    return LLMRouter(
        MockLLMClient(
            default_response=json.dumps(payload)
        ),
        config=RouterConfig._default(),
    )


def plan():

    return {
        "tasks": [
            {
                "node_id": "locate",
                "description": "Find bug",
                "assigned_agent": "retriever",
            },
            {
                "node_id": "impact",
                "description": "Analyze callers",
                "assigned_agent": "navigator",
                "dependencies": ["locate"],
            },
            {
                "node_id": "fix",
                "description": "Correct calculation",
                "assigned_agent": "coder",
                "dependencies": ["impact"],
            },
            {
                "node_id": "test",
                "description": "Run tests",
                "assigned_agent": "tester",
                "dependencies": ["fix"],
            },
        ]
    }


def example(tmp_path):

    file = tmp_path / "calc.py"

    file.write_text(
        "def add(a, b):\n"
        "    return a - b\n",
        encoding="utf-8",
    )

    evidence = Evidence(
        chunk_id="calc.py:1-2",
        citation=Citation(
            path="calc.py",
            commit="abc123",
            start_line=1,
            end_line=2,
        ),
        content=file.read_text(encoding="utf-8"),
        source_type="code",
        retrieval="bm25",
    )

    payload = {
        "edits": [
            {
                "chunk_id": evidence.chunk_id,
                "start_line": 2,
                "end_line": 2,
                "replacement_lines": [
                    "    return a + b"
                ],
            }
        ]
    }

    return file, evidence, payload


def test_planner_validates_dag_and_accounts_usage():

    agent = PlannerAgent(router(plan()))

    result = agent.run(
        AgentState(task_input="Fix add")
    )

    assert len(result["task_graph"]) == 4

    assert (
        result["task_graph"][2].dependencies
        == ["impact"]
    )

    assert result["tokens_used"] > 0


@pytest.mark.parametrize(
    "dependency",
    ["missing", "test"],
)
def test_planner_rejects_bad_dependencies(dependency):

    payload = plan()

    payload["tasks"][0]["dependencies"] = [
        dependency
    ]

    with pytest.raises(ValueError):
        PlannerAgent.parse_plan(
            json.dumps(payload)
        )


def test_coder_generates_applicable_patch_without_writing(
    tmp_path,
):
    file, evidence, payload = example(tmp_path)

    original = file.read_bytes()

    state = AgentState(
        task_input="Fix add",
        collected_evidence=[evidence],
    )

    result = CoderAgent(
        router(payload),
        tmp_path,
    ).run(state)

    patch = result["draft_patches"][0]

    assert patch.base_commit == "abc123"

    assert file.read_bytes() == original

    applied = subprocess.run(
        [
            "git",
            "-c",
            "core.autocrlf=false",
            "apply",
            "--check",
            "-",
        ],
        cwd=tmp_path,
        input=patch.diff.encode("utf-8"),
        capture_output=True,
        check=False,
    )

    assert applied.returncode == 0, applied.stderr.decode(
        "utf-8",
        errors="replace",
    )

    assert result["tokens_used"] > 0
    assert file.read_bytes() == original


def test_coder_rejects_out_of_range_edit(tmp_path):

    _, evidence, payload = example(tmp_path)

    payload["edits"][0]["end_line"] = 3

    state = AgentState(
        task_input="Fix add",
        collected_evidence=[evidence],
    )

    with pytest.raises(
        ValueError,
        match="outside",
    ):
        CoderAgent(
            router(payload),
            tmp_path,
        ).run(state)


def test_coder_without_evidence_does_not_call_llm(tmp_path):

    llm = router({"edits": []})

    result = CoderAgent(
        llm,
        tmp_path,
    ).run(
        AgentState(task_input="Fix add")
    )

    assert result["draft_patches"] == []
    assert llm.call_history == []


def test_orchestrator_with_new_agents(tmp_path):

    _, evidence, payload = example(tmp_path)

    def retrieve(state):
        return {
            "collected_evidence": [evidence],
            "tool_calls": 0,
        }

    def test_patch(state):

        assert state.draft_patches

        return {
            "current_test_report": TestReport(
                passed=True,
                total_run=1,
            )
        }

    orchestrator = RepoPilotOrchestrator(
        planner=PlannerAgent(router(plan())),
        retriever=retrieve,
        coder=CoderAgent(router(payload), tmp_path),
        tester=test_patch,
    )

    result = orchestrator.invoke(
        AgentState(task_input="Fix add")
    )

    assert result.final_answer.test_report.passed
    assert result.final_answer.diffs
    assert result.tokens_used > 0


def test_coder_rejects_stale_evidence(tmp_path):

    file, evidence, payload = example(tmp_path)

    file.write_text(
        "def add(a, b):\n"
        "    return a * b\n",
        encoding="utf-8",
    )

    llm = router(payload)

    result = CoderAgent(
        llm,
        tmp_path,
    ).run(
        AgentState(
            task_input="Fix add",
            collected_evidence=[evidence],
        )
    )

    assert result["draft_patches"] == []
    assert llm.call_history == []


def test_empty_patch_is_not_a_successful_fix():

    orchestrator = RepoPilotOrchestrator(
        coder=lambda state: {"draft_patches": []}
    )

    report = orchestrator.test_node(
        AgentState(task_input="Fix add")
    )

    assert report["current_test_report"].passed is False
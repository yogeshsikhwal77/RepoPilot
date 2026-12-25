import json

from repopilot.llm.router import LLMRouter, RouterConfig
from repopilot.orchestrator.state import AgentState
from repopilot.runtime import build_orchestrator
from repopilot.sandbox.runner import DockerSandboxRunner
from tests.unit.test_planner_coder import plan


class ScriptedClient:
    def __init__(self):
        self.calls = []
        self.drafts = 0

    def complete(self, prompt, model, system_prompt="", **kwargs):
        data = json.loads(prompt)

        if "Planner" in system_prompt:
            self.calls.append("planner")
            response = plan()

        elif "Coder" in system_prompt:
            self.calls.append("coder")
            self.drafts += 1

            matches = [
                (ev, number)
                for ev in data["evidence"]
                if ev["path"] == "calc.py"
                for number, source in enumerate(ev["lines"], start=ev["start_line"])
                if source == f"{number}:     return a - b"
            ]
            assert matches, "Expected numbered subtraction line in calc.py evidence"
            chunk, line = matches[0]

            response = {
                "edits": [{
                    "chunk_id": chunk["chunk_id"],
                    "start_line": line,
                    "end_line": line,
                    "replacement_lines": [
                        "    return a * b"
                        if self.drafts == 1
                        else "    return a + b"
                    ],
                }]
            }

        elif "Reflector" in system_prompt:
            self.calls.append("reflector")

            response = {
                "failure_type": "assertion_error",
                "root_cause": "Wrong operator",
                "next_action": "Use addition",
            }

        elif "Verifier" in system_prompt:
            self.calls.append("verifier")

            response = {
                "approved": True,
                "reasoning": "Correct addition",
            }

        else:
            raise AssertionError("Unknown agent prompt")

        return {
            "content": json.dumps(response),
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "cost_usd": 0.00001,
        }


def fixture_repo(tmp_path):
    (tmp_path / "calc.py").write_text(
        "def add(a, b):\n    return a - b\n",
        encoding="utf-8",
    )

    (tmp_path / "test_calc.py").write_text(
        "from calc import add\n\n"
        "def test_add():\n"
        "    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )


def test_real_pipeline_retries_and_verifies(tmp_path):
    fixture_repo(tmp_path)

    client = ScriptedClient()

    router = LLMRouter(
        client,
        config=RouterConfig._default(),
    )

    runtime = build_orchestrator(
        tmp_path,
        router,
        trusted_local=True,
    )

    result = runtime.invoke(
        AgentState(task_input="Fix add in calc.py")
    )

    assert result.loop_count == 1

    assert client.calls == [
        "planner",
        "coder",
        "reflector",
        "coder",
        "verifier",
    ]

    assert result.verification_verdict.approved
    assert result.final_answer.test_report.passed
    assert result.final_answer.test_report.ran_full_suite
    assert not result.final_answer.test_report.network_isolated
    assert result.final_answer.diffs

    assert "test_calc.py::test_add" in result.impact_set

    assert all(
        node.status == "completed"
        for node in result.task_graph
    )

    assert "return a - b" in (
        tmp_path / "calc.py"
    ).read_text()


def test_runtime_fails_closed_without_docker(tmp_path):
    fixture_repo(tmp_path)

    client = ScriptedClient()

    runtime = build_orchestrator(
        tmp_path,
        LLMRouter(client, config=RouterConfig._default()),
        sandbox_runner=DockerSandboxRunner(
            docker_binary="missing-docker"
        ),
    )

    outcome = runtime.tester._execute_command(
        ["pytest"], tmp_path
    )

    assert not outcome.success
    assert not outcome.network_disabled
    assert "Sandbox unavailable" in outcome.stderr


def test_nested_budget_prevents_agent_calls(tmp_path):
    fixture_repo(tmp_path)

    budget = tmp_path / "budget.yaml"

    budget.write_text(
        "budget:\n  max_tokens: 10\n",
        encoding="utf-8",
    )

    client = ScriptedClient()

    runtime = build_orchestrator(
        tmp_path,
        LLMRouter(client, config=RouterConfig._default()),
        trusted_local=True,
        budget_config_path=budget,
    )

    result = runtime.invoke(
        AgentState(
            task_input="Fix add",
            tokens_used=10,
        )
    )

    assert client.calls == []
    assert not result.verification_verdict.approved
    assert not result.final_answer.diffs


def test_strict_verifier_rejects_nonisolated_report(tmp_path):
    from repopilot.agents.verifier import VerifierAgent
    from tests.unit.test_reflector_verifier import candidate
    from tests.unit.test_planner_coder import router

    state = candidate(tmp_path)

    llm = router({
        "approved": True,
        "reasoning": "Approve",
    })

    verifier = VerifierAgent(
        llm,
        tmp_path,
        require_isolation=True,
    )

    verdict = verifier.run(state)["verification_verdict"]

    assert not verdict.approved
    assert not llm.call_history

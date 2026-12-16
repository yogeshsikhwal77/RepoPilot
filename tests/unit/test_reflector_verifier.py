import pytest

from repopilot.agents.reflector import ReflectorAgent
from repopilot.agents.verifier import VerifierAgent
from repopilot.agents.coder import CoderAgent
from repopilot.orchestrator.graph import RepoPilotOrchestrator
from repopilot.orchestrator.state import AgentState, TestReport
from repopilot.orchestrator.state import Patch
from tests.unit.test_planner_coder import example, router


def test_reflector_appends_feedback_and_usage():

    llm = router({
        "failure_type": "assertion_error",
        "root_cause": "Wrong operator",
        "next_action": "Replace subtraction with addition",
    })

    state = AgentState(
        task_input="Fix add",
        reflection_notes=["Earlier"],
        current_test_report=TestReport(
            passed=False,
            total_run=1,
        ),
    )

    delta = ReflectorAgent(llm).run(state)

    assert delta["reflection_notes"][0] == "Earlier"

    assert "addition" in delta["reflection_notes"][1]

    assert delta["tokens_used"] > 0


def candidate(tmp_path):

    _, evidence, payload = example(tmp_path)

    state = AgentState(
        task_input="Fix add",
        collected_evidence=[evidence],
    )

    state.draft_patches = CoderAgent(
        router(payload),
        tmp_path,
    ).run(state)["draft_patches"]

    state.current_test_report = TestReport(
        passed=True,
        total_run=2,
        ran_full_suite=True,
    )

    return state


def test_verifier_approves_valid_candidate(tmp_path):

    state = candidate(tmp_path)

    llm = router({
        "approved": True,
        "reasoning": "Matches issue",
    })

    verdict = VerifierAgent(
        llm,
        tmp_path,
    ).run(state)["verification_verdict"]

    assert verdict.approved
    assert verdict.executable_checks_passed

    assert "return a - b" in (
        tmp_path / "calc.py"
    ).read_text()


@pytest.mark.parametrize(
    "report",
    [
        TestReport(
            passed=False,
            total_run=1,
            ran_full_suite=True,
        ),
        TestReport(
            passed=True,
            total_run=0,
            ran_full_suite=True,
        ),
        TestReport(
            passed=True,
            total_run=1,
            ran_full_suite=False,
        ),
    ],
)
def test_verifier_blocks_incomplete_test_reports(
    tmp_path,
    report,
):

    state = candidate(tmp_path)
    state.current_test_report = report

    llm = router({
        "approved": True,
        "reasoning": "Approve",
    })

    verdict = VerifierAgent(
        llm,
        tmp_path,
    ).run(state)["verification_verdict"]

    assert not verdict.approved
    assert not llm.call_history


def test_verifier_rejects_unjustified_patch(tmp_path):

    state = candidate(tmp_path)
    state.collected_evidence = []

    llm = router({
        "approved": True,
        "reasoning": "Approve",
    })

    verdict = VerifierAgent(
        llm,
        tmp_path,
    ).run(state)["verification_verdict"]

    assert not verdict.approved


def test_verifier_rejects_syntax_error(tmp_path):
    _, evidence, _ = example(tmp_path)

    state = AgentState(
        task_input="Fix add",
        collected_evidence=[evidence],
    )

    state.draft_patches = [
        Patch(
            filepath="calc.py",
            base_commit="abc123",
            diff=(
                "--- a/calc.py\n"
                "+++ b/calc.py\n"
                "@@ -1,2 +1,2 @@\n"
                " def add(a, b):\n"
                "-    return a - b\n"
                "+    return a +\n"
            ),
        )
    ]

    state.current_test_report = TestReport(
        passed=True,
        total_run=1,
        ran_full_suite=True,
    )

    verdict = VerifierAgent(
        router({
            "approved": True,
            "reasoning": "Approve",
        }),
        tmp_path,
    ).run(state)["verification_verdict"]

    assert not verdict.approved
    assert not verdict.executable_checks_passed


def test_graph_blocks_model_rejected_patch(tmp_path):

    state = candidate(tmp_path)

    verifier = VerifierAgent(
        router({
            "approved": False,
            "reasoning": "Unrelated change",
        }),
        tmp_path,
    )

    orchestrator = RepoPilotOrchestrator(

        coder=lambda _: {
            "draft_patches": state.draft_patches
        },

        tester=lambda _: {
            "current_test_report": state.current_test_report
        },

        verifier=verifier,
    )

    result = orchestrator.invoke(state)

    assert result.verification_verdict.approved is False
    assert result.final_answer.diffs == []

    assert (
        result.final_answer.verification_verdict.approved
        is False
    )

    assert result.tokens_used > 0


def test_verifier_rejects_invalid_review(tmp_path):

    state = candidate(tmp_path)

    llm = router({
        "approved": "true",
        "reasoning": "Invalid type",
    })

    verdict = VerifierAgent(
        llm,
        tmp_path,
    ).run(state)["verification_verdict"]

    assert not verdict.approved
    assert verdict.executable_checks_passed


def test_verifier_rejects_change_outside_cited_lines(tmp_path):

    state = candidate(tmp_path)

    ev = state.collected_evidence[0]
    ev.citation.end_line = 1
    ev.content = "def add(a, b):"

    llm = router({
        "approved": True,
        "reasoning": "Approve",
    })

    verdict = VerifierAgent(
        llm,
        tmp_path,
    ).run(state)["verification_verdict"]

    assert not verdict.approved
    assert not llm.call_history
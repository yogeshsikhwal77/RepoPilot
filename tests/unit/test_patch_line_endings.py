import pytest

from repopilot.agents.coder import CoderAgent
from repopilot.agents.tester import TesterAgent
from repopilot.orchestrator.state import AgentState

from tests.unit.test_planner_coder import example, router


@pytest.mark.parametrize("eol", [b"\n", b"\r\n"])
@pytest.mark.parametrize("final", [True, False])
def test_patch_eol(tmp_path, eol, final):
    path, evidence, payload = example(tmp_path)

    raw = eol.join([
        b"def add(a, b):",
        b"    return a - b",
    ])

    if final:
        raw += eol

    path.write_bytes(raw)

    state = AgentState(
        task_input="Fix add",
        collected_evidence=[evidence],
    )

    patch = CoderAgent(
        router(payload),
        tmp_path,
    ).run(state)["draft_patches"][0]

    TesterAgent(
        tmp_path,
        use_local_fallback=False,
    )._apply_patch(tmp_path, patch)

    assert path.read_bytes() == raw.replace(
        b"a - b",
        b"a + b",
    )
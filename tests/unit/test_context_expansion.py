from repopilot.orchestrator.state import (
    AgentState,
    Citation,
    Evidence,
)

from repopilot.retrieval.context_expansion import (
    expand_methods,
)


def test_class_expands_to_methods(tmp_path):
    source = tmp_path / "widget.py"

    source.write_text(
        "class Widget:\n"
        '    """A reusable widget."""\n'
        "    def __init__(self, name):\n"
        "        self.name = name\n",
        encoding="utf-8",
    )

    evidence = Evidence(
        chunk_id="widget.py:1-2",
        citation=Citation(
            path="widget.py",
            commit="abc123",
            start_line=1,
            end_line=2,
        ),
        content=(
            'class Widget:\n'
            '    """A reusable widget."""'
        ),
        source_type="code",
        retrieval="bm25",
    )

    state = AgentState(
        task_input="Fix Widget name validation",
        collected_evidence=[evidence],
    )

    expanded = expand_methods(tmp_path, state)

    assert len(expanded.collected_evidence) == 2

    method = expanded.collected_evidence[0]

    assert method.chunk_id == "widget.py:3-4"
    assert "__init__" in method.content
    assert method.citation.commit == "abc123"

    repeated = expand_methods(tmp_path, expanded)

    assert len(repeated.collected_evidence) == 2

    assert len(state.collected_evidence) == 1
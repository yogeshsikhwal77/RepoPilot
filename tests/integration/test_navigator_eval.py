from eval.metrics import EvalTask
from eval.run_eval import search_navigator, to_evidence
from repopilot.agents.navigator import NavigatorAgent
from repopilot.indexing.coverage_map import build_coverage_map
from repopilot.indexing.parser import parse_repo
from repopilot.indexing.symbol_graph import SymbolGraph


def test_navigator_real_graph_and_coverage(tmp_path):

    (tmp_path / "calc.py").write_text(
        "def divide(a, b):\n"
        "    return a / b\n\n"
        "def ratio(a, b):\n"
        "    return divide(a, b)\n"
    )

    (tmp_path / "test_calc.py").write_text(
        "from calc import ratio\n\n"
        "def test_ratio():\n"
        "    assert ratio(6, 2) == 3\n"
    )

    task = EvalTask(
        task_id="local",
        repo="local/calc",
        base_commit="abc123",
        problem_statement="divide",
        gold_files=["calc.py"],
    )

    hits = search_navigator(tmp_path, task, k=5)

    assert any(
        hit.citation.path == "calc.py"
        for hit in hits
    )

    files = parse_repo(
        tmp_path,
        commit=task.base_commit,
    )

    chunks = [
        chunk
        for file in files
        for chunk in file.chunks
    ]

    seed = next(
        chunk
        for chunk in chunks
        if chunk.symbol == "divide"
    )

    navigator = NavigatorAgent(
        SymbolGraph.build(files),
        build_coverage_map(tmp_path, chunks),
        chunks,
    )

    report = navigator.navigate(
        "divide",
        seed_evidence=[
            to_evidence(seed, 1.0, "bm25")
        ],
    )

    assert report.impact_set.hop_by_symbol["calc.ratio"] == 1

    assert (
        "test_calc.py::test_ratio"
        in report.impact_set.covering_tests
    )

    assert any(
        hit.retrieval == "graph"
        and "def ratio" in hit.content
        for hit in report.evidence
    )
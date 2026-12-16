"""Build the complete repository repair pipeline."""

from pathlib import Path

from repopilot.agents.coder import CoderAgent
from repopilot.agents.navigator import NavigatorAgent
from repopilot.agents.planner import PlannerAgent
from repopilot.agents.reflector import ReflectorAgent
from repopilot.agents.retriever import RetrievalConfig, RetrieverAgent
from repopilot.agents.tester import TesterAgent
from repopilot.agents.verifier import VerifierAgent

from repopilot.indexing.bm25 import BM25Index
from repopilot.indexing.coverage_map import build_coverage_map
from repopilot.indexing.embedder import VectorIndex, get_embedder
from repopilot.indexing.parser import parse_repo
from repopilot.indexing.symbol_graph import SymbolGraph

from repopilot.llm.router import LLMRouter
from repopilot.orchestrator.graph import RepoPilotOrchestrator
from repopilot.retrieval.hybrid import HybridRetriever
from repopilot.sandbox.runner import DockerSandboxRunner


def build_orchestrator(
    repo_path: str | Path,
    router: LLMRouter,
    *,
    trusted_local: bool = False,
    sandbox_runner: DockerSandboxRunner | None = None,
    budget_config_path: str | Path | None = None,
) -> RepoPilotOrchestrator:

    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository directory does not exist.")

    runner = sandbox_runner

    if not trusted_local:
        runner = runner or DockerSandboxRunner(
            allow_local_fallback=False
        )

        if runner.allow_local_fallback:
            raise ValueError(
                "Untrusted repositories cannot use local fallback."
            )

    parsed = parse_repo(root)

    chunks = [
        chunk
        for file in parsed
        for chunk in file.chunks
    ]

    if not chunks:
        raise ValueError("No indexable Python source found.")

    graph = SymbolGraph.build(parsed)
    coverage = build_coverage_map(root, chunks)
    config = RetrievalConfig.from_yaml()

    hybrid = HybridRetriever(
        chunks={c.id: c for c in chunks},
        lexical=BM25Index().build(chunks),
        dense=VectorIndex(
            get_embedder("hashing")
        ).build(chunks),
        candidate_k=config.candidate_k,
        rrf_k=config.rrf_k,
        w_lexical=config.w_lexical,
        w_dense=config.w_dense,
        config_path=None,
    )

    return RepoPilotOrchestrator(
        planner=PlannerAgent(router),

        retriever=RetrieverAgent(
            hybrid,
            graph,
            cfg=config,
        ),

        navigator=NavigatorAgent(
            graph,
            coverage,
            chunks,
            max_hops=config.hop_limit,
        ),

        coder=CoderAgent(router, root),

        tester=TesterAgent(
            root,
            sandbox_runner=runner,
            use_local_fallback=trusted_local,
        ),

        reflector=ReflectorAgent(router),

        verifier=VerifierAgent(
            router,
            root,
            require_isolation=not trusted_local,
        ),

        budget_config_path=budget_config_path,
    )
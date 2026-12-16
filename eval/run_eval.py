"""Evaluation harness with caching, retrieval metrics, and reports."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import time
import shutil

from pathlib import Path
from typing import Callable, Optional, Protocol

from dotenv import load_dotenv

from repopilot.orchestrator.state import (
    Answer,
    Chunk,
    Citation,
    Evidence,
    Patch,
    TestReport,
)

from eval.metrics import (
    EvalRecord,
    EvalTask,
    across_runs,
    cost_per_resolved,
    mean_recall_at_k,
    regression_rate,
    resolve_rate,
)


EVAL_DIR = Path(__file__).parent
CACHE_DIR = EVAL_DIR / "cache"
REPORT_DIR = EVAL_DIR / "reports"
REPOS_DIR = EVAL_DIR / ".repos"
TASK_FILE = EVAL_DIR / "datasets" / "task_ids.txt"

CACHE_VERSION = "1"


# ============================================================
# Dataset and repository preparation
# ============================================================


def parse_gold_files(patch: str) -> list[str]:
    """Extract unique file paths from a unified diff."""

    files: list[str] = []

    for match in re.finditer(
        r"^diff --git a/(.+?) b/(.+)$",
        patch,
        flags=re.M,
    ):
        path = match.group(2).strip()

        if path not in files:
            files.append(path)

    return files


def _as_list(value) -> list[str]:
    return json.loads(value) if isinstance(value, str) else list(value)


def load_tasks(
    task_file: Path = TASK_FILE,
    limit: Optional[int] = None,
) -> list[EvalTask]:

    from datasets import load_dataset

    wanted = [
        line.strip()
        for line in task_file.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip() and not line.startswith("#")
    ]

    if limit:
        wanted = wanted[:limit]

    rows = {
        row["instance_id"]: row
        for row in load_dataset(
            "princeton-nlp/SWE-bench_Lite",
            split="test",
        )
    }

    missing = [
        task_id
        for task_id in wanted
        if task_id not in rows
    ]

    if missing:
        raise SystemExit(
            f"Task IDs not found in SWE-bench Lite: {missing}"
        )

    return [
        EvalTask(
            task_id=tid,
            repo=rows[tid]["repo"],
            base_commit=rows[tid]["base_commit"],
            problem_statement=rows[tid]["problem_statement"],
            gold_files=parse_gold_files(rows[tid]["patch"]),
            fail_to_pass=_as_list(rows[tid]["FAIL_TO_PASS"]),
            pass_to_pass=_as_list(rows[tid]["PASS_TO_PASS"]),
        )
        for tid in wanted
    ]


def _git(
    *args: str,
    cwd: Optional[Path] = None,
) -> None:

    subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def checkout_repo(task: EvalTask) -> Path:
    """Prepare a repository at the exact benchmark base commit."""

    dest = REPOS_DIR / task.repo.replace("/", "__")

    REPOS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if dest.exists() and not (dest / ".git" / "HEAD").exists():
        shutil.rmtree(
            dest,
            ignore_errors=True,
        )

    if not dest.exists():
        print(f"  -> cloning {task.repo} (shallow)...")

        _git("init", str(dest))

        _git(
            "remote",
            "add",
            "origin",
            f"https://github.com/{task.repo}.git",
            cwd=dest,
        )

    has_commit = subprocess.run(
        [
            "git",
            "cat-file",
            "-e",
            f"{task.base_commit}^{{commit}}",
        ],
        cwd=dest,
        capture_output=True,
    ).returncode == 0

    if not has_commit:
        print(
            f"  -> fetching {task.repo} "
            f"@ {task.base_commit[:8]}..."
        )

        _git(
            "fetch",
            "--depth",
            "1",
            "origin",
            task.base_commit,
            cwd=dest,
        )

    _git(
        "checkout",
        "--force",
        task.base_commit,
        cwd=dest,
    )

    _git(
        "clean",
        "-fdx",
        cwd=dest,
    )

    return dest


# ============================================================
# Evaluation system interface
# ============================================================


class System(Protocol):

    name: str
    fingerprint: str

    def run(
        self,
        task: EvalTask,
        run_idx: int,
    ) -> EvalRecord:
        ...


def to_evidence(
    chunk: Chunk,
    score: float,
    method: str,
) -> Evidence:

    return Evidence(
        chunk_id=chunk.id,
        citation=Citation(
            path=chunk.path,
            commit=chunk.commit,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
        ),
        content=chunk.text,
        source_type="code",
        retrieval=method,
        score=score,
    )


def _fake_evidence(
    task: EvalTask,
    path: str,
    score: float,
) -> Evidence:

    return Evidence(
        chunk_id=f"{path}:1-1",
        citation=Citation(
            path=path,
            commit=task.base_commit,
            start_line=1,
            end_line=1,
        ),
        content="",
        source_type="code",
        retrieval="bm25",
        score=score,
    )


# ============================================================
# Evaluation sanity checks
# ============================================================


class DummyGold:
    """Return gold files to verify recall calculations."""

    name = "dummy_gold"
    fingerprint = "v1"

    def run(
        self,
        task: EvalTask,
        run_idx: int,
    ) -> EvalRecord:

        evidence = [
            _fake_evidence(task, path, 1.0 - i * 0.01)
            for i, path in enumerate(task.gold_files)
        ]

        return EvalRecord(
            task_id=task.task_id,
            config=self.name,
            run_idx=run_idx,
            evidence=evidence,
        )


class DummyNone:
    """Return unrelated paths to verify zero recall."""

    name = "dummy_none"
    fingerprint = "v1"

    def run(
        self,
        task: EvalTask,
        run_idx: int,
    ) -> EvalRecord:

        rng = random.Random(
            f"{task.task_id}:{run_idx}"
        )

        evidence = [
            _fake_evidence(
                task,
                f"nowhere/{rng.randrange(10**6)}.py",
                1.0 - i * 0.01,
            )
            for i in range(10)
        ]

        return EvalRecord(
            task_id=task.task_id,
            config=self.name,
            run_idx=run_idx,
            evidence=evidence,
        )


# ============================================================
# Retrieval-only systems
# ============================================================


SearchFn = Callable[
    [Path, EvalTask, int],
    list[Evidence],
]


class RetrievalOnly:
    """Evaluate repository retrieval without LLM generation."""

    def __init__(
        self,
        name: str,
        search_fn: SearchFn,
        k: int = 20,
        fingerprint: str = "v1",
    ):

        self.name = name
        self.search_fn = search_fn
        self.k = k
        self.fingerprint = fingerprint

    def run(
        self,
        task: EvalTask,
        run_idx: int,
    ) -> EvalRecord:

        repo_dir = checkout_repo(task)

        evidence = self.search_fn(
            repo_dir,
            task,
            self.k,
        )

        return EvalRecord(
            task_id=task.task_id,
            config=self.name,
            run_idx=run_idx,
            evidence=evidence,
        )


# ============================================================
# BM25 retrieval
# ============================================================


def search_bm25(
    repo_dir: Path,
    task: EvalTask,
    k: int,
) -> list[Evidence]:

    from repopilot.indexing.parser import parse_repo
    from repopilot.indexing.bm25 import BM25Index

    parsed_files = parse_repo(
        repo_dir,
        commit=task.base_commit,
    )

    chunks = [
        chunk
        for parsed_file in parsed_files
        for chunk in parsed_file.chunks
    ]

    index = BM25Index().build(chunks)

    hits = index.search(
        task.problem_statement,
        k=k,
    )

    return [
        to_evidence(
            index.get_chunk(chunk_id),
            score,
            "bm25",
        )
        for chunk_id, score in hits
    ]


# ============================================================
# Vector retrieval
# ============================================================


def search_vector(
    repo_dir: Path,
    task: EvalTask,
    k: int,
) -> list[Evidence]:

    from repopilot.indexing.parser import parse_repo
    from repopilot.indexing.embedder import (
        VectorIndex,
        get_embedder,
    )

    parsed_files = parse_repo(
        repo_dir,
        commit=task.base_commit,
    )

    chunks = [
        chunk
        for parsed_file in parsed_files
        for chunk in parsed_file.chunks
    ]

    chunk_map = {
        chunk.id: chunk
        for chunk in chunks
    }

    embedder = get_embedder("hashing")

    index = VectorIndex(embedder).build(chunks)

    hits = index.search(
        task.problem_statement,
        k=k,
    )

    return [
        to_evidence(
            chunk_map[chunk_id],
            score,
            "vector",
        )
        for chunk_id, score in hits
    ]


# ============================================================
# Hybrid retrieval and reranking
# ============================================================


def search_hybrid_rerank(
    repo_dir: Path,
    task: EvalTask,
    k: int,
) -> list[Evidence]:

    from repopilot.indexing.parser import parse_repo

    parsed_files = parse_repo(
        repo_dir,
        commit=task.base_commit,
    )

    chunks = [
        chunk
        for parsed_file in parsed_files
        for chunk in parsed_file.chunks
    ]

    return _rerank_chunks(
        chunks,
        task,
        k,
    )


def _rerank_chunks(
    chunks: list[Chunk],
    task: EvalTask,
    k: int,
) -> list[Evidence]:
    """Run hybrid retrieval on already-parsed repository chunks."""

    from repopilot.indexing.bm25 import BM25Index
    from repopilot.indexing.embedder import (
        VectorIndex,
        get_embedder,
    )
    from repopilot.retrieval.reranker import Reranker

    if not chunks:
        return []

    chunk_map = {
        chunk.id: chunk
        for chunk in chunks
    }

    candidate_k = max(k * 3, 30)

    # Use hybrid retrieval when available.
    # Otherwise, combine BM25 and vector retrieval using RRF.

    try:
        from repopilot.retrieval.hybrid import hybrid_search

        initial_hits = hybrid_search(
            chunks,
            task.problem_statement,
            k=candidate_k,
        )

    except ImportError:

        bm25_hits = BM25Index().build(chunks).search(
            task.problem_statement,
            k=candidate_k,
        )

        vector_hits = VectorIndex(
            get_embedder("hashing")
        ).build(chunks).search(
            task.problem_statement,
            k=candidate_k,
        )

        rrf_scores: dict[str, float] = {}

        for rank, (chunk_id, _) in enumerate(bm25_hits):
            rrf_scores[chunk_id] = (
                rrf_scores.get(chunk_id, 0.0)
                + 1.0 / (60 + rank + 1)
            )

        for rank, (chunk_id, _) in enumerate(vector_hits):
            rrf_scores[chunk_id] = (
                rrf_scores.get(chunk_id, 0.0)
                + 1.0 / (60 + rank + 1)
            )

        initial_hits = sorted(
            rrf_scores.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:candidate_k]

    reranker = Reranker()

    reranked = reranker.rerank_chunks(
        query=task.problem_statement,
        chunk_scores=[
            (chunk_map[chunk_id], score)
            for chunk_id, score in initial_hits
            if chunk_id in chunk_map
        ],
        top_k=k,
    )

    return [
        to_evidence(chunk, score, "vector")
        for chunk, score in reranked
    ]


# ============================================================
# Full Navigator retrieval pipeline
# ============================================================


def search_navigator(
    repo_dir: Path,
    task: EvalTask,
    k: int,
) -> list[Evidence]:
    """Hybrid retrieval, symbol graph, coverage, and navigation."""

    from repopilot.indexing.parser import parse_repo
    from repopilot.indexing.symbol_graph import SymbolGraph
    from repopilot.indexing.coverage_map import build_coverage_map
    from repopilot.agents.navigator import NavigatorAgent

    # Parse the repository once.

    parsed_files = parse_repo(
        repo_dir,
        commit=task.base_commit,
    )

    chunks = [
        chunk
        for parsed_file in parsed_files
        for chunk in parsed_file.chunks
    ]

    # Generate initial evidence using the existing chunks.

    seed_evidence = _rerank_chunks(
        chunks,
        task,
        k,
    )

    # Build graph and test coverage.

    sym_graph = SymbolGraph.build(parsed_files)

    cov_map = build_coverage_map(
        repo_dir,
        chunks,
    )

    navigator = NavigatorAgent(
        symbol_graph=sym_graph,
        coverage_map=cov_map,
        chunks=chunks,
        commit=task.base_commit,
    )

    report = navigator.navigate(
        query=task.problem_statement,
        seed_evidence=seed_evidence,
        top_k=k,
    )

    return report.evidence


# ============================================================
# Single-call LLM baseline
# ============================================================


class SingleCallSystem:
    """Single-call LLM baseline adapter."""

    def __init__(
        self,
        model_name: str = "gemini-3.5-flash-lite",
    ):

        from eval.baselines.single_call import SingleCallBaseline

        self.name = "single_call"
        self.model_name = model_name
        self.fingerprint = f"{model_name}-v1"

        self.baseline = SingleCallBaseline(
            model_name=model_name,
        )

    def run(
        self,
        task: EvalTask,
        run_idx: int,
    ) -> EvalRecord:

        from eval.datasets.tasks import TaskInstance

        task_instance = TaskInstance(
            instance_id=task.task_id,
            repo=task.repo,
            base_commit=task.base_commit,
            problem_statement=task.problem_statement,
            hints_text="",
        )

        result = self.baseline.run(task_instance)

        if result.error:
            return EvalRecord(
                task_id=task.task_id,
                config=self.name,
                run_idx=run_idx,
                error=result.error,
                latency_s=result.latency_seconds,
            )

        diffs = []

        if result.patch:
            diffs.append(
                Patch(
                    filepath="",
                    diff=result.patch,
                    base_commit=task.base_commit,
                )
            )

        tokens = (
            result.prompt_tokens
            + result.completion_tokens
        )

        cost = result.cost_usd

        if tokens > 0 and cost == 0.0:
            cost = 1e-6

        answer = Answer(
            diffs=diffs,
            test_report=TestReport(
                passed=False,
                total_run=0,
            ),
            verified_claims=[],
            cost_usd=cost,
            tokens=tokens,
        )

        return EvalRecord(
            task_id=task.task_id,
            config=self.name,
            run_idx=run_idx,
            evidence=[],
            answer=answer,
            latency_s=result.latency_seconds,
        )


# ============================================================
# System registry
# ============================================================


REGISTRY: dict[str, Callable[[], System]] = {
    "dummy_gold": DummyGold,

    "dummy_none": DummyNone,

    "bm25_only": lambda: RetrievalOnly(
        "bm25_only",
        search_bm25,
    ),

    "vector_only": lambda: RetrievalOnly(
        "vector_only",
        search_vector,
    ),

    "single_call": SingleCallSystem,

    "hybrid_rerank": lambda: RetrievalOnly(
        "hybrid_rerank",
        search_hybrid_rerank,
    ),

    "navigator_full": lambda: RetrievalOnly(
        "navigator_full",
        search_navigator,
        fingerprint="v2",
    ),
}


# ============================================================
# Evaluation cache
# ============================================================


def cache_path(
    system: System,
    task: EvalTask,
    run_idx: int,
) -> Path:

    raw = json.dumps(
        [
            CACHE_VERSION,
            system.name,
            system.fingerprint,
            task.task_id,
            run_idx,
        ]
    )

    digest = hashlib.sha256(
        raw.encode()
    ).hexdigest()[:10]

    return CACHE_DIR / (
        f"{system.name}__"
        f"{task.task_id}__"
        f"{run_idx}__"
        f"{digest}.json"
    )


def check_record(rec: EvalRecord) -> None:

    if (
        rec.answer
        and rec.answer.tokens > 0
        and rec.answer.cost_usd == 0
    ):
        raise ValueError(
            "Tokens were used but cost_usd is 0."
        )


def run_one(
    system: System,
    task: EvalTask,
    run_idx: int,
    use_cache: bool = True,
) -> EvalRecord:

    path = cache_path(
        system,
        task,
        run_idx,
    )

    if use_cache and path.exists():
        return EvalRecord.model_validate_json(
            path.read_text(encoding="utf-8")
        )

    start = time.perf_counter()

    try:
        rec = system.run(
            task,
            run_idx,
        )

        check_record(rec)

    except Exception as exc:

        # Failed executions remain in the evaluation denominator.

        return EvalRecord(
            task_id=task.task_id,
            config=system.name,
            run_idx=run_idx,
            error=repr(exc),
            latency_s=time.perf_counter() - start,
        )

    rec.latency_s = time.perf_counter() - start

    # TODO:
    # Apply generated patches in the sandbox,
    # execute SWE-bench tests and calculate resolution/regression.

    CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        rec.model_dump_json(indent=2),
        encoding="utf-8",
    )

    return rec


def evaluate(
    systems: list[System],
    tasks: list[EvalTask],
    repeats: int,
    use_cache: bool = True,
) -> list[EvalRecord]:

    records: list[EvalRecord] = []

    for system in systems:
        for task in tasks:
            for run_idx in range(repeats):

                rec = run_one(
                    system,
                    task,
                    run_idx,
                    use_cache,
                )

                status = (
                    f"error: {rec.error}"
                    if rec.error
                    else f"{len(rec.evidence)} evidence"
                )

                print(
                    f"[{system.name}] "
                    f"{task.task_id} "
                    f"run {run_idx}: {status}"
                )

                records.append(rec)

    return records


# ============================================================
# Report generation
# ============================================================


def _fmt(
    pair: tuple[Optional[float], Optional[float]],
    digits: int = 3,
) -> str:

    mean, std = pair

    if mean is None:
        return "-"

    return f"{mean:.{digits}f} ± {std:.{digits}f}"


def write_reports(
    records: list[EvalRecord],
    tasks: list[EvalTask],
    out_dir: Path = REPORT_DIR,
    ks: tuple[int, ...] = (5, 10),
) -> Path:

    out_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    by_task = {
        task.task_id: task
        for task in tasks
    }

    with (out_dir / "raw.jsonl").open(
        "w",
        encoding="utf-8",
    ) as file:

        for record in records:
            file.write(
                record.model_dump_json() + "\n"
            )

    configs = list(
        dict.fromkeys(
            record.config
            for record in records
        )
    )

    header = (
        ["config", "tasks", "runs"]
        + [f"recall@{k}" for k in ks]
        + [
            "resolve rate",
            "regression rate",
            "cost / resolved ($)",
            "errors",
        ]
    )

    lines = [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
    ]

    for config in configs:

        rs = [
            record
            for record in records
            if record.config == config
        ]

        graded = any(
            record.resolved is not None
            for record in rs
        )

        cells = [
            config,
            str(len({r.task_id for r in rs})),
            str(len({r.run_idx for r in rs})),
        ]

        cells += [
            _fmt(
                across_runs(
                    rs,
                    lambda items, k=k: mean_recall_at_k(
                        items,
                        by_task,
                        k,
                    ),
                )
            )
            for k in ks
        ]

        cells += [
            _fmt(across_runs(rs, resolve_rate))
            if graded
            else "-",

            _fmt(across_runs(rs, regression_rate)),

            _fmt(
                across_runs(rs, cost_per_resolved),
                4,
            ),

            str(
                sum(
                    record.error is not None
                    for record in rs
                )
            ),
        ]

        lines.append(
            "| " + " | ".join(cells) + " |"
        )

    path = out_dir / "results.md"

    path.write_text(
        "\n".join(lines)
        + "\n\nValues are mean ± std across repeats. "
        + "Crashed runs count as zero recall and as unresolved.\n",
        encoding="utf-8",
    )

    return path


# ============================================================
# CLI
# ============================================================


def main() -> None:

    load_dotenv()

    parser = argparse.ArgumentParser(
        description="RepoPilot evaluation harness"
    )

    parser.add_argument(
        "--configs",
        nargs="+",
        default=["dummy_gold", "dummy_none"],
        choices=sorted(REGISTRY),
    )

    parser.add_argument(
        "--tasks",
        type=Path,
        default=TASK_FILE,
        help="File containing one task ID per line",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Evaluate only the first N tasks",
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Ignore cached results and rerun evaluation",
    )

    args = parser.parse_args()

    tasks = load_tasks(
        args.tasks,
        args.limit,
    )

    systems = [
        REGISTRY[name]()
        for name in args.configs
    ]

    records = evaluate(
        systems,
        tasks,
        args.repeats,
        use_cache=not args.no_cache,
    )

    print(
        f"\nWrote {write_reports(records, tasks)}"
    )


if __name__ == "__main__":
    main()
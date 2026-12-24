# How RepoPilot selects evidence and edits code

A repair can fail at three separate points. Search may miss the right file, context selection may drop the relevant lines, or the model may edit the wrong statement. This guide traces the data at each point. For the execution graph and an end-to-end retry example, see [Architecture](architecture.md).

## Seven agents, four model-backed roles

[Runtime construction](../src/repopilot/runtime.py) connects four agents to the model router. The other three use local search, graph traversal and test execution. A task assigned to an agent does not imply a separate model call.

| Agent | Mechanism | Output to inspect |
|---|---|---|
| [Planner](../src/repopilot/agents/planner.py) | Validates a structured plan generated from the issue | Task descriptions, dependencies and role assignments in `task_graph` |
| [Retriever](../src/repopilot/agents/retriever.py) | Extracts queries, fuses two rankings and expands graph neighbors | Source excerpts in `collected_evidence` |
| [Navigator](../src/repopilot/agents/navigator.py) | Follows callers and identifies related tests | Additional evidence and the `impact_set` |
| [Coder](../src/repopilot/agents/coder.py) | Selects source lines, requests structured edits and builds unified diffs | `draft_patches` |
| [Tester](../src/repopilot/agents/tester.py) | Applies drafts to a temporary copy and runs tests | `current_test_report`, including failures and isolation status |
| [Reflector](../src/repopilot/agents/reflector.py) | Turns failure output into a diagnosis and suggested next action | `reflection_notes` for the next draft |
| [Verifier](../src/repopilot/agents/verifier.py) | Checks patch and test evidence before requesting model review | Approval and executable checks in `verification_verdict` |

## 1. From an issue to ranked chunks

Consider the illustrative issue “Calling `Cart.total` raises `ValueError` in `shop/cart.py`.” The [scheduler](../src/repopilot/orchestrator/scheduler.py) adds descriptions assigned to the current role. The Retriever extracts up to eight distinct queries, including file paths, exception names, dotted identifiers and quoted text. Extraction order matters when the issue contains many identifiers.

For each query the [hybrid retriever](../src/repopilot/retrieval/hybrid.py) runs two searches over the same [index](indexing.md).

- **BM25** rewards matching tokens and accounts for term frequency, rarity and chunk length. An uncommon identifier can distinguish one implementation from many related files.
- **Vector search** compares normalized feature-hashing vectors by dot product. The default vector representation uses code tokens. An optional learned embedding backend is described in the indexing guide.

### Worked example of reciprocal rank fusion

The [retrieval configuration](../configs/retrieval.yaml) supplies a fusion constant of 60 and weights of 0.45 for BM25 and 0.40 for vector search. Ranks start at one. Each appearance contributes `weight / (60 + rank)`. The retriever sums contributions across both lists and all queries.

| Illustrative chunk | BM25 rank | Vector rank | Score for one query |
|---|---:|---:|---:|
| A | 1 | Absent | 0.45 / 61 ≈ 0.00738 |
| B | 4 | 2 | 0.45 / 64 + 0.40 / 62 ≈ 0.01348 |

B wins because both searches found it near the top. The scores express relative rank. The graph weight in YAML does not enter this two-list calculation. Graph expansion happens afterward.

With the repository configuration loaded, the runtime requests up to 50 candidates per search and keeps ten fused seeds. The current `RetrievalConfig.from_yaml` reads `final_top_k` but leaves `candidate_k` at its default of 50. Changing `initial_top_k` alone therefore has no effect on this path.

## 2. From ranked chunks to the Coder prompt

```mermaid
flowchart TD
    Q[Extracted queries] --> B[BM25]
    Q --> V[Hashed vector search]
    B --> F[Reciprocal rank fusion]
    V --> F
    F --> S[Seeds and graph neighbors]
    S --> N[Navigator]
    N --> I[Impacted tests for Tester]
    N --> M[Merge unique evidence]
    S --> M
    M --> C[Validate source and select context]
    C --> P[Numbered lines for Coder]
```

The [graph expansion](../src/repopilot/retrieval/graph_expand.py) step adds neighbors to the seeds. The Navigator traces upstream callers through [impact analysis](../src/repopilot/retrieval/impact.py). Its [reranker](../src/repopilot/retrieval/reranker.py) adds symbol, path and content matches to the base score and subtracts a penalty for graph distance. The scheduler keeps existing evidence and appends previously unseen chunk IDs. A Navigator ranking is therefore only one input to the final prompt.

The Coder makes a separate selection.

1. Read the cited file under the repository root and check that the range and excerpt agree with the source.
2. For an explicit reference such as `shop/cart.py:42`, look in already retrieved files and add up to 12 lines on either side. This step cannot recover a file absent from those sources.
3. Prefer explicit production references, then other production code, bundled dependencies, examples or documentation, and finally tests. Within each group, score issue overlap and cues such as function definitions.
4. Skip duplicate ranges and chunks that exceed the remaining character budget. Select at most ten chunks, including at most two test chunks. The 11,000-character limit applies to the compact evidence before numbering and prompt metadata.
5. Prefix each source line with its actual line number for the model. Keep the original source separately for constructing diffs.

### Why file recall can be misleading

In the held-out Django auto-reloader case, retrieval found `django/utils/autoreload.py`, but none of its chunks appeared in the Coder's final selection. In the Flask routes case, the available evidence already lacked the CLI implementation. Inspecting the available and selected lists separately distinguishes these two failure modes.

## 3. From a model response to a patch

The [Coder prompt](../src/repopilot/llm/prompts/coder.md) asks for edits tied to a supplied chunk. For a two-line addition function with a subtraction on line 2, the Coder can return the following edit.

```json
{
  "edits": [
    {
      "chunk_id": "calc.py:1-2",
      "start_line": 2,
      "end_line": 2,
      "replacement_lines": ["    return a + b"]
    }
  ]
}
```

The range is inclusive. The Coder replaces `lines[start_line - 1:end_line]` and applies edits from the end of each file toward the beginning. Earlier changes therefore cannot shift a later edit's coordinates. The prefix shown to the model is absent from the replacement text.

The Coder rejects unknown chunk IDs, overlapping ranges and mixed base commits. It compiles changed Python and checks for newly unreachable statements. A syntactically valid change can still be ineffective. In the development Astropy example, generated code landed inside a docstring and left the executable logic unchanged.

## 4. Model escalation and repair retries

| Decision | Trigger | What changes |
|---|---|---|
| [Router escalation](../src/repopilot/llm/router.py) | The initial response fails a configured check, such as invalid JSON or a rejected edit structure | A stronger model receives the request during the same stage |
| [Graph retry](../src/repopilot/orchestrator/graph.py) | A test run fails and the execution budget permits another attempt | Reflection adds failure information before the Coder drafts again |

The [Groq profile](../configs/routing.yaml) pairs GPT-OSS 20B with GPT-OSS 120B. Calls that pass a loop index of at least one can start on the stronger tier. When a call escalates, the router aggregates usage across both attempts. A reported completion total can therefore exceed a single request's output limit.

An empty edit list leaves no candidate for external grading. A test failure is different because the runtime has an executable candidate and a failure report to inspect. The independent [benchmark script](../eval/generate_prediction.py) drafts a candidate and leaves grading to the SWE-bench harness.

## 5. Diagnosing a run

| Observation | First check |
|---|---|
| Expected file missing from available evidence | Extracted queries, index coverage and fused seeds |
| File available but correct function missing from selected evidence | Candidate ranges, source validation, priority and remaining budget |
| Model points to a line within a valid chunk but invents a new chunk ID | Compare the returned ID with the exact IDs in the Coder prompt |
| Patch applies but behavior is unchanged | Read the diff beside the original function, then inspect the failing test |
| Tests pass but no approved diff is returned | Check full-suite status, test count, impacted tests, isolation and the verification verdict |

For executable examples, see the [Coder tests](../tests/unit/test_coder_optimization.py), [router tests](../tests/unit/test_router.py) and [scripted repair integration test](../tests/integration/test_runtime.py). The [evaluation report](../eval/reports/benchmark_summary.md) separates development observations from held-out results.

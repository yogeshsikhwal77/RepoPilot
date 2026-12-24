# RepoPilot architecture

RepoPilot takes a Python repository and a bug report and proposes a unified diff. The CLI and web dashboard share the same repair runtime. The SWE-bench prediction script uses a shorter path and delegates grading to an external harness.

## Entry points

| Entry | Repository selection | Result |
|---|---|---|
| [CLI](../src/repopilot/cli.py) | A local directory supplied with `--repo` | Terminal output and an optional `.patch` or `.diff` outside the target repository |
| [Web API](../src/repopilot/api/routes/repairs.py) | A name in the [repository registry](../src/repopilot/api/services/repositories.py), initially `demo_repo` | A job with stored events, status and repair details |
| [SWE-bench prediction](../eval/generate_prediction.py) | An archived copy of the task's base commit | A candidate prediction for external grading |

```mermaid
flowchart TD
    Browser[React dashboard] -->|HTTP| API[FastAPI]
    API --> Worker[Repair worker]
    Worker --> DB[(SQLite)]
    DB --> Events[Event history and stream]
    Events -->|Server-sent events| Browser
    Worker --> Runtime[Repair runtime]
    CLI[Command line] --> Runtime
    Runtime --> Index[Source index and symbol graph]
    Index --> Flow[LangGraph repair workflow]
    Flow -->|Selected evidence| Router[Model router]
    Flow -->|Tests on a copy| Docker[Docker runner]
    Flow --> Answer[Report and any approved diff]
```

The [API application](../src/repopilot/api/main.py) uses `~/.repopilot/repopilot.db` by default. Its [event routes](../src/repopilot/api/routes/events.py) provide history at `/api/repairs/{job_id}/events` and live updates at `/api/repairs/{job_id}/stream`. The [benchmark endpoint](../src/repopilot/api/routes/benchmarks.py) reads published reports separately from repair history.

## What happens during one repair

Suppose a user reports that `add(2, 3)` returns `-1`. The [runtime integration test](../tests/integration/test_runtime.py) uses a scripted model to reproduce this case. It deliberately proposes multiplication first, then addition. That makes the retry path testable without relying on a live model.

1. **Build the index.** [build_orchestrator](../src/repopilot/runtime.py) parses the source and builds chunks, a symbol graph, a test coverage map and two search indexes. A repository with no indexable Python source stops here.
2. **Plan.** The Planner translates the issue into tasks. The [scheduler](../src/repopilot/orchestrator/scheduler.py) combines the issue with role-specific task descriptions.
3. **Locate evidence.** The Retriever finds candidate chunks. The Navigator uses those chunks to explore related symbols and identify impacted tests. Both run inside the same graph node, in that order.
4. **Draft.** The [Coder](../src/repopilot/agents/coder.py) checks citations against source files, selects evidence and asks for structured edits. In the example, the first draft changes the subtraction to multiplication.
5. **Test.** The [Tester](../src/repopilot/agents/tester.py) applies the diff to a temporary copy. It runs impacted tests first when available, then the full suite if those pass. Multiplication returns six, so the example test fails.
6. **Reflect.** With budget left, the Reflector records the failure and the Coder drafts again using the existing evidence. The second draft returns five. The retry does not rebuild the index or repeat retrieval.
7. **Verify and respond.** The [Verifier](../src/repopilot/agents/verifier.py) checks the patch and test report before requesting a relevance review. The runtime releases a diff only when verification and tests pass.

### How retries stop

```mermaid
flowchart TD
    Draft[Draft edits] --> Test[Run tests]
    Test -->|Pass| Verify[Check candidate and verdict]
    Test -->|Fail| Budget{Retry available?}
    Budget -->|Yes| Reflect[Analyze failure]
    Reflect --> Draft
    Budget -->|No| Verify
    Verify --> Gate{Tests passed and patch approved?}
    Gate -->|Yes| Accept[Return diff and report]
    Gate -->|No| Reject[Withhold diff and report outcome]
```

The [graph](../src/repopilot/orchestrator/graph.py) maps the routing value `respond` from `route_after_test` to the **verify** node before assembling the final answer. Exhausting the retry budget cannot turn a failed test into an approved patch. An exception raised during generation can end a job before the test loop begins.

## How evidence reaches the model

[Hybrid retrieval](../src/repopilot/retrieval/hybrid.py) combines BM25 lexical search with cosine similarity over normalized vectors. The standard runtime selects the [hashing embedder](../src/repopilot/indexing/embedder.py). It converts code tokens into fixed-size vectors locally. The default path needs no embedding API.

Weighted reciprocal rank fusion adds `weight / (k + rank)` for each list containing a chunk. A chunk that ranks highly in both lists accumulates contributions from both. The Navigator then considers graph relationships and test impact.

The Coder performs a separate selection step. It prioritizes explicit line references in files already retrieved and limits the context to ten chunks, including at most two test chunks. Its 11,000-character selection budget applies before line numbers and other prompt fields are added. A file can rank well in search while the relevant function never reaches the model.

For example, the SymPy issue cited line 743 of `sympy/printing/latex.py`. Selecting the surrounding lines located the right assignment. Numbering each source line helped the model replace line 743 instead of inserting a second assignment on line 742. The [evaluation report](../eval/reports/benchmark_summary.md) records this as a development task.

## State and operational boundaries

The [shared state](../src/repopilot/orchestrator/state.py) carries the issue, tasks, evidence, impacted tests, drafts, test report, reflection notes, verification verdict and usage counters. The graph checks [configured limits](../configs/budget.yaml) for loops, tokens, estimated cost and tool calls at stage boundaries. A call already in progress can consume additional tokens.

- **Source exposure.** The [live provider](../src/repopilot/llm/provider.py) receives prompts that can contain repository code. Use repositories you are authorized to share with the provider.
- **Execution.** The CLI and web service disable local test fallback. The [Docker runner](../src/repopilot/sandbox/runner.py) executes tests with network isolation. Parsing, model calls and orchestration still run on the host.
- **Acceptance.** The Verifier requires a nonempty passing full suite, coverage of the requested impacted tests and isolation for the standard runtime. It checks patch paths and base consistency. Tests can miss behavior outside their assertions.
- **Tooling.** The [MCP modules](../src/repopilot/mcp/) provide additional tool interfaces. The default runtime wires retrieval, patch generation and the Docker runner directly.

## How benchmark predictions differ

The prediction script calls the planning, retrieval and drafting nodes directly. It adds [context expansion](../src/repopilot/retrieval/context_expansion.py) after retrieval and checks patch applicability with `git apply --check`. The independent run leaves grading to SWE-bench. A saved JSONL row therefore means a candidate exists. The harness report establishes whether it resolved the issue.

The feedback-assisted Flask retry used external failure information. It is recorded separately from both the eight development issues and the twelve held-out issues.

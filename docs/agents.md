# Agent System

RepoPilot divides software repair into seven specialized agents. Each agent handles a specific stage of the repair process and exchanges information through a shared execution state.

The system combines LLM-based reasoning with deterministic search, static analysis and automated testing.

## Agent overview

| Agent | Responsibility | Execution method |
|---|---|---|
| Planner | Interpret the issue and create repair tasks | LLM |
| Retriever | Find relevant source code | Hybrid search |
| Navigator | Analyze dependencies and affected tests | Graph traversal |
| Coder | Generate candidate source edits | LLM + validation |
| Tester | Execute candidate patches against tests | Docker + pytest |
| Reflector | Analyze unsuccessful repair attempts | LLM |
| Verifier | Evaluate candidate correctness | Deterministic checks + LLM |

## Execution workflow

```mermaid
flowchart TD
    A[User Issue] --> B[Planner]
    B --> C[Retriever]
    C --> D[Navigator]
    D --> E[Coder]
    E --> F[Tester]

    F --> G{Tests passed?}

    G -->|Yes| H[Verifier]
    G -->|No| I{Retry budget available?}

    I -->|Yes| J[Reflector]
    J --> E

    I -->|No| H

    H --> K{Approved?}
    K -->|Yes| L[Verified Candidate]
    K -->|No| M[Rejected Candidate]
```

A successful first attempt normally executes six agents. The Reflector is activated only when another repair attempt is required.

---

## 1. Planner

**Purpose:** Convert a natural-language issue into an actionable repair plan.

The Planner interprets the user's problem, identifies the expected behavior and decomposes the repair into smaller tasks.

### Example

User input:

> Division produces incorrect results when the quotient contains a fractional value.

A possible repair plan:

1. Locate the division implementation.
2. Identify the relevant arithmetic behavior.
3. Inspect existing input validation.
4. Correct the implementation.
5. Run affected tests.
6. Verify the candidate patch.

The Planner provides direction for the repair pipeline. Source modifications are handled separately by the Coder.

**Implementation:** [planner.py](../src/repopilot/agents/planner.py)

---

## 2. Retriever

**Purpose:** Find source code relevant to the reported issue.

The Retriever extracts search queries from the issue description and searches the repository indexes.

It combines:

- BM25 lexical retrieval
- Vector similarity search
- Reciprocal Rank Fusion
- Graph-based evidence expansion
- Candidate deduplication

Retrieved code is represented as evidence with source citations.

### Example

For a discount calculation issue, relevant evidence might include:

```text
pricing.py:8-15
checkout.py:20-35
tests/test_pricing.py:4-18
```

These citations allow later agents to associate proposed edits with specific repository locations.

**Implementation:** [retriever.py](../src/repopilot/agents/retriever.py)

---

## 3. Navigator

**Purpose:** Understand relationships between retrieved source code and surrounding repository components.

A relevant search result may identify where a function is called while the underlying defect exists elsewhere.

The Navigator explores the repository's symbol graph to discover related definitions and dependencies.

```mermaid
flowchart LR
    A[order_total] --> B[shipping_fee]
    A --> C[discount calculation]
    D[test_order_total] --> A
```

For a shipping calculation issue, both `order_total()` and `shipping_fee()` may be relevant.

The Navigator:

- Expands evidence through graph relationships
- Examines connected symbols
- Reranks candidate source chunks
- Identifies potentially affected tests
- Produces an impact set for the Tester

The impact set is an estimate based on available repository information.

**Implementation:** [navigator.py](../src/repopilot/agents/navigator.py)

---

## 4. Coder

**Purpose:** Generate minimal source modifications grounded in repository evidence.

The Coder receives the issue, relevant repair tasks, retrieved evidence and any feedback from previous attempts.

It generates structured source edits using chunk identifiers and line numbers.

### Structured edit format

```json
{
  "edits": [
    {
      "chunk_id": "orders/shipping.py:1-5",
      "start_line": 2,
      "end_line": 2,
      "replacement_lines": [
        "    if subtotal >= 5000:"
      ]
    }
  ]
}
```

The application converts validated edits into unified diffs.

```diff
-    if subtotal > 5000:
+    if subtotal >= 5000:
```

### Edit validation

The Coder implementation checks that:

- Referenced evidence chunks exist
- Edit ranges remain within their cited source locations
- Replacement lines follow the expected format
- Independent edits do not overlap

The Coder prompt also instructs the model to preserve existing behavior, indentation, control flow and public interfaces.

If the available evidence is insufficient, the model can return an empty edit list.

**Implementation:** [coder.py](../src/repopilot/agents/coder.py)

**Prompt:** [coder.md](../src/repopilot/llm/prompts/coder.md)

---

## 5. Tester

**Purpose:** Determine whether the candidate patch passes the repository's tests.

The Tester creates a temporary workspace, copies the repository and applies the generated changes.

It supports a two-stage testing strategy.

```mermaid
flowchart TD
    A[Candidate Patch] --> B[Temporary Workspace]
    B --> C[Apply Patch]
    C --> D{Impacted tests available?}

    D -->|Yes| E[Run Impacted Tests]
    D -->|No| F[Run Full Suite]

    E -->|Pass| F
    E -->|Fail| G[Failure Report]

    F --> H[Test Report]
```

Running affected tests first can identify unsuccessful candidates before executing the complete suite.

The test report records information such as:

- Number of tests executed
- Failed test identifiers
- Execution logs
- Full-suite completion
- Network isolation status

Web-based repairs require Docker-isolated execution.

**Implementation:** [tester.py](../src/repopilot/agents/tester.py)

---

## 6. Reflector

**Purpose:** Analyze unsuccessful repair attempts and generate actionable feedback.

When a candidate fails testing, the Reflector examines the failure information and identifies a possible cause.

Its feedback can guide the next Coder attempt.

### Example feedback

```json
{
  "failure_type": "Boundary condition",
  "root_cause": "The comparison excludes the threshold value.",
  "next_action": "Check whether the threshold should be inclusive."
}
```

The feedback is stored in the shared state and supplied to the Coder.

Subsequent edits are generated against the original source evidence. Previously rejected candidates are not automatically treated as applied changes.

The retry process is bounded by the configured execution budget.

**Implementation:** [reflector.py](../src/repopilot/agents/reflector.py)

**Prompt:** [reflector.md](../src/repopilot/llm/prompts/reflector.md)

---

## 7. Verifier

**Purpose:** Decide whether a candidate patch is technically acceptable for user review.

The Verifier combines executable checks with an LLM-based correctness assessment.

### Stage 1 — Deterministic validation

The implementation checks conditions including:

- A non-empty passing test report
- Full-suite execution
- Required sandbox isolation
- Coverage of impacted tests
- Valid patch paths
- Consistent patch base revisions
- Patch applicability
- Python syntax validity

Candidates that fail these checks are rejected before model-based review.

### Stage 2 — Technical review

The LLM evaluates the candidate against the original issue, retrieved evidence, generated patch and test report.

It considers whether the repair:

- Addresses the reported defect
- Preserves existing functionality
- Avoids unrelated modifications
- Maintains appropriate validation
- Introduces any evident regression

### Example verdict

```json
{
  "approved": true,
  "reasoning": "The inclusive comparison corrects the shipping threshold while preserving the existing fee calculation."
}
```

A verified result indicates that the candidate satisfied the implemented checks and technical review. It does not guarantee correctness for every possible input.

Approval does not authorize automatic merging or deployment.

**Implementation:** [verifier.py](../src/repopilot/agents/verifier.py)

**Prompt:** [verifier.md](../src/repopilot/llm/prompts/verifier.md)

---

## Shared state and orchestration

RepoPilot uses LangGraph to coordinate execution through `AgentState`.

The state contains the issue, evidence, candidate patches, test reports, reflection feedback and resource usage.

Agents return updates to this state as the workflow progresses.

The orchestration graph controls conditional transitions, including whether to retry after a failed test.

Execution limits are used to control:

- Token consumption
- Model cost
- Tool calls
- Reflection iterations

These limits help prevent repeated unsuccessful attempts from consuming unrestricted resources.

## Example execution

The following measurements come from a local repair demonstration involving an incorrect shipping fee threshold.

| Agent | Result | Tokens |
|---|---|---:|
| Planner | Created 5 repair tasks | 908 |
| Retriever | Retrieved 6 evidence items | 0 |
| Navigator | Completed dependency analysis | 0 |
| Coder | Generated 1 candidate patch | 2,932 |
| Tester | Passed 6 tests | 0 |
| Reflector | Skipped | 0 |
| Verifier | Approved candidate | 2,379 |
| **Total** | **Verified** | **6,219** |

A zero-token entry indicates that the stage did not consume LLM tokens during this run.

## Source references

| Component | Implementation |
|---|---|
| Agent base classes | [base.py](../src/repopilot/agents/base.py) |
| Execution graph | [graph.py](../src/repopilot/orchestrator/graph.py) |
| Shared state | [state.py](../src/repopilot/orchestrator/state.py) |
| Task scheduling | [scheduler.py](../src/repopilot/orchestrator/scheduler.py) |
| LLM routing | [router.py](../src/repopilot/llm/router.py) |
| Runtime initialization | [runtime.py](../src/repopilot/runtime.py) |

## Related documentation

- [System Architecture](architecture.md)
- [Retrieval and Indexing](retrieval.md)
- [Evaluation and Results](evaluation.md)
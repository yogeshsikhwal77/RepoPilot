# System Architecture

RepoPilot is a multi-agent software repair system that analyzes Python repositories, identifies relevant source code, generates candidate patches and validates them through automated testing.

It combines retrieval-augmented generation (RAG), graph-based code navigation, LLM reasoning and isolated code execution.

## Architecture overview

```mermaid
flowchart TD
    A[User] --> B[Web Dashboard]
    A --> C[CLI]
    B --> D[FastAPI Backend]

    D --> E[Repair Runtime]
    C --> E

    E --> F[Repository Indexing]
    F --> G[Hybrid Retrieval]
    F --> H[Symbol Graph]
    F --> I[Test Coverage Map]

    G --> J[LangGraph Orchestrator]
    H --> J
    I --> J

    J --> K[Agent Pipeline]
    K --> L[LLM Router]
    K --> M[Docker Sandbox]

    K --> N[Verification]
    N --> O[Repair Result]

    O --> P[Candidate Patch]
    O --> Q[Test Report]

    D --> R[(SQLite)]
```

The system is organized into four main layers.

| Layer | Responsibility |
|---|---|
| Interface | Accept repair requests and display results |
| Orchestration | Coordinate agents, execution state and retries |
| Intelligence | Retrieve code, analyze dependencies and generate repairs |
| Execution | Apply candidate patches in temporary workspaces and run tests |

## 1. Interface layer

RepoPilot supports two entry points.

### CLI

The command-line interface allows developers to submit repair requests directly from a terminal.

It initializes the repair runtime and executes the agent pipeline.

### Web dashboard

The React dashboard provides an interactive interface for:

- Selecting local Python repositories
- Submitting issue descriptions
- Monitoring agent execution
- Inspecting generated patches
- Reviewing repair history
- Exploring benchmark results

The dashboard communicates with a FastAPI backend. Repair jobs run in background workers, allowing the interface to remain responsive during execution.

SQLite stores repair jobs, execution events, outcomes and usage metrics.

## 2. Repository intelligence

Before generating a repair, RepoPilot builds a searchable representation of the target repository.

```mermaid
flowchart LR
    A[Python Source] --> B[AST Parser]
    B --> C[Code Chunks]
    B --> D[Symbols and Imports]

    C --> E[BM25 Index]
    C --> F[Vector Index]
    D --> G[Symbol Graph]
    C --> H[Coverage Map]
```

The repository representation includes:

- Source chunks with file paths and line numbers
- Functions, classes and method definitions
- Import and call relationships
- Lexical and vector search indexes
- Estimated relationships between source code and tests

This allows the repair pipeline to select relevant evidence without placing the entire repository into the LLM context.

See [Retrieval and Indexing](retrieval.md) for implementation details.

## 3. Agent orchestration

RepoPilot uses LangGraph to coordinate seven specialized agents through a shared execution state.

```mermaid
flowchart TD
    A[Issue Description] --> B[Planner]
    B --> C[Retriever]
    C --> D[Navigator]
    D --> E[Coder]
    E --> F[Tester]

    F --> G{Tests passed?}

    G -->|Yes| H[Verifier]
    G -->|No| I{Retry available?}

    I -->|Yes| J[Reflector]
    J --> E

    I -->|No| H

    H --> K[Final Result]
```

The Retriever and Navigator operate within the evidence-gathering stage of the orchestration graph.

The Reflector executes when testing fails and the configured retry budget permits another attempt.

The orchestration layer also tracks resource consumption and prevents uncontrolled repair loops.

### Shared execution state

Agents exchange information through `AgentState`.

| State field | Purpose |
|---|---|
| `task_input` | Original issue description |
| `collected_evidence` | Retrieved source code and citations |
| `impact_set` | Potentially affected tests |
| `draft_patches` | Candidate source modifications |
| `current_test_report` | Latest test execution results |
| `reflection_notes` | Feedback from unsuccessful attempts |
| `verification_verdict` | Final technical assessment |
| `loop_count` | Number of repair retries |
| `tokens_used` | Accumulated token consumption |

Each agent reads the information required for its task and returns updates to the shared state.

See [Agent System](agents.md) for individual agent responsibilities.

## 4. LLM integration

The LLM layer provides a common interface for model-dependent operations.

The Planner, Coder, Reflector and Verifier use language models for tasks requiring interpretation or reasoning.

Retrieval, graph traversal and test execution use deterministic implementations in the standard repair runtime.

The LLM router manages model selection, structured responses and usage accounting.

Agent instructions are maintained separately in:

```text
src/repopilot/llm/prompts/
├── planner.md
├── coder.md
├── reflector.md
└── verifier.md
```

Separating prompts from agent implementation allows repair behavior to be refined independently of the orchestration logic.

## 5. Patch execution and verification

Generated patches are evaluated inside a temporary copy of the target repository.

```mermaid
flowchart LR
    A[Original Repository] --> B[Temporary Workspace]
    C[Candidate Patch] --> B
    B --> D[Docker Sandbox]
    D --> E[Test Report]
    E --> F[Verifier]
    F --> G[Repair Result]
```

For web-based repairs, the runtime requires Docker isolation and disables local execution fallback.

The verification process checks:

- Patch structure and file paths
- Source-code validity
- Test execution results
- Full-suite completion
- Sandbox isolation
- Relevance to the original issue

A verified patch is presented to the user for review. The original repository remains unchanged.

Verification does not automatically commit, merge or deploy code.

## 6. Example repair

Consider an order-processing application with the following issue:

> Customers are charged a shipping fee when their order value is exactly ₹5,000, even though orders of ₹5,000 or more qualify for free shipping.

RepoPilot identifies the relevant shipping calculation and generates the following patch.

```diff
 def shipping_fee(subtotal):
-    if subtotal > 5000:
+    if subtotal >= 5000:
         return 0

     return 499
```

The candidate is evaluated against the repository's test suite.

Results from a local demonstration:

| Metric | Result |
|---|---:|
| Files changed | 1 |
| Tests passed | 6/6 |
| Tokens consumed | 6,219 |
| Execution time | 20.6 seconds |
| Reflection loops | 0 |
| Final status | Verified |

This example demonstrates how an issue description becomes a localized, tested candidate patch.

## 7. Technology stack

| Component | Technology |
|---|---|
| Core implementation | Python |
| Agent orchestration | LangGraph |
| Data validation | Pydantic |
| Source analysis | Python AST |
| Retrieval | BM25, vector similarity and graph traversal |
| LLM integration | Configurable LLM router |
| Execution environment | Docker |
| Backend | FastAPI |
| Database | SQLite and SQLAlchemy |
| Frontend | React, TypeScript and Vite |
| Testing | pytest |

## 8. Source code organization

```text
src/repopilot/
├── agents/          # Specialized repair agents
├── api/             # Backend routes and repair services
├── indexing/        # Parsing and repository indexes
├── llm/             # Model providers, routing and prompts
├── mcp/             # Tool integration modules
├── orchestrator/    # Workflow graph and shared state
├── retrieval/       # Search, ranking and graph expansion
├── sandbox/         # Isolated execution
├── cli.py           # Command-line interface
└── runtime.py       # Runtime initialization
```

## Design decisions

| Decision | Motivation |
|---|---|
| Specialized agents | Separate planning, retrieval, generation and verification |
| Hybrid retrieval | Combine identifier matching with vector similarity |
| Graph-based navigation | Discover dependencies beyond direct search matches |
| Structured source edits | Ground modifications in retrieved source locations |
| Temporary workspaces | Preserve the original repository during evaluation |
| Bounded retries | Control execution time and model usage |
| Independent verification | Review candidate correctness after testing |

## Related documentation

- [Agent System](agents.md)
- [Retrieval and Indexing](retrieval.md)
- [Installation and Configuration](setup.md)
- [Usage Guide](usage.md)
- [Evaluation and Results](evaluation.md)
<div align="center">

# RepoPilot

### Multi-Agent AI System for Automated Repository Repair

An evidence-grounded AI coding system that understands Python repositories,
generates repair patches, executes tests in Docker, and iteratively
improves unsuccessful repairs.

[![CI](https://github.com/yogeshsikhwal77/RepoPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/yogeshsikhwal77/RepoPilot/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-1C3C3C)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Sandbox-2496ED?logo=docker&logoColor=white)

![Tests](https://img.shields.io/badge/Tests-249%20Passed-22C55E)
![Agents](https://img.shields.io/badge/AI%20Agents-7-8B5CF6)
![Evaluation](https://img.shields.io/badge/Evaluation-SWE--bench%20Lite-F59E0B)

[Quick Start](#quick-start) ·
[Architecture](docs/architecture.md) ·
[Agent Internals](docs/agents.md) ·
[Benchmarks](eval/reports/benchmark_summary.md) ·
[Documentation](#documentation)

</div>

---

## Overview

Repairing a software defect across a large repository requires locating
relevant code, understanding dependencies, identifying affected tests,
generating a compatible change and verifying its behavior.

RepoPilot divides this process among seven specialized agents coordinated
through LangGraph.

The system builds a searchable representation of a Python repository,
retrieves relevant source evidence, generates structured edits and
evaluates candidate patches inside isolated Docker environments.

When tests fail, a reflection agent analyzes the failure and provides
feedback for another repair attempt within a bounded execution budget.

A React dashboard provides real-time execution monitoring, repair history,
patch inspection and benchmark visualization.

## Project Highlights

| Capability | Implementation |
|---|---|
| Multi-agent orchestration | Seven specialized agents coordinated through LangGraph |
| Repository understanding | Python AST parsing and symbol dependency graphs |
| Retrieval | BM25, vector search and reciprocal rank fusion |
| Context selection | Source-aware ranking and explicit line references |
| Patch generation | Structured JSON edits converted into unified diffs |
| Execution | Docker-based isolated testing |
| Self-correction | Failure analysis and bounded reflection loops |
| Verification | Executable checks and model-assisted review |
| Model routing | Adaptive model selection and escalation |
| Monitoring | Live execution events through Server-Sent Events |
| Evaluation | Synthetic repair tasks and official SWE-bench grading |

---

## Example Repair

### Issue

> Customers are being charged more when a discount is applied.
> Correct the pricing calculation while preserving input validation
> and existing tests.

### Defective implementation

```python
def calculate_price(price, discount_percent):
    if price < 0:
        raise ValueError("Invalid price")

    if not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount")

    discount = price * discount_percent / 100

    return price + discount
```

### Expected repair

```diff
-    return price + discount
+    return price - discount
```

### Expected behavior

| Price | Discount | Before | After |
|---:|---:|---:|---:|
| 100 | 10% | 110 | 90 |
| 200 | 25% | 250 | 150 |
| 100 | 100% | 200 | 0 |

The included demo repository contains this reproducible defect,
along with calculation and input validation tests.

Generate the demo and run the repair pipeline:

```powershell
python scripts/create_demo_repo.py

repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation while preserving validation and existing tests." --output ./artifacts/discount_fix.patch
```

A successful execution produces a verified unified diff while
leaving the original target repository unchanged.

---

## System Architecture

```mermaid
flowchart TD

    A[User Issue] --> B{Interface}

    B --> C[React Dashboard]
    B --> D[Command Line]

    C --> E[FastAPI Backend]
    E --> F[Repair Runtime]
    D --> F

    F --> G[Repository Indexing]

    G --> H[AST Parser]
    G --> I[Symbol Graph]
    G --> J[BM25 Index]
    G --> K[Vector Index]

    H --> L[Repository Context]
    I --> L
    J --> L
    K --> L

    L --> M[Planner]

    M --> N[Retriever]
    N --> O[Navigator]
    O --> P[Coder]

    P --> Q[Docker Tester]

    Q -->|Failed with budget remaining| R[Reflector]
    R --> P

    Q -->|Passed or budget exhausted| S[Verifier]

    S --> T{Verification approved?}

    T -->|Yes and tests passed| U[Verified Patch]
    T -->|No| V[Repair Rejected]

    E --> W[(SQLite)]
    W --> X[Execution History]
    X --> C

    classDef agent fill:#312e81,stroke:#818cf8,color:#ffffff
    classDef retrieval fill:#164e63,stroke:#22d3ee,color:#ffffff
    classDef success fill:#14532d,stroke:#4ade80,color:#ffffff
    classDef failure fill:#7f1d1d,stroke:#f87171,color:#ffffff

    class M,N,O,P,Q,R,S agent
    class H,I,J,K,L retrieval
    class U success
    class V failure
```

The execution graph maintains shared repair state, tracks resource
consumption and controls transitions between agents.

The CLI and dashboard use the same underlying repair runtime.

[Read the complete architecture documentation →](docs/architecture.md)

---

## Multi-Agent System

RepoPilot combines model-backed agents with deterministic retrieval,
graph traversal and execution components.

| Agent | Responsibility | Primary output |
|---|---|---|
| Planner | Decomposes the issue into repair tasks | Task graph |
| Retriever | Searches indexed repository content | Source evidence |
| Navigator | Analyzes dependencies and affected tests | Expanded evidence and impact set |
| Coder | Generates evidence-grounded source edits | Candidate patches |
| Tester | Executes impacted tests and the full suite | Test report |
| Reflector | Diagnoses unsuccessful repair attempts | Corrective feedback |
| Verifier | Evaluates patch integrity and test results | Verification verdict |

The Planner, Coder, Reflector and Verifier use model inference.
The Retriever, Navigator and Tester primarily perform deterministic
operations.

### Shared execution state

Agents communicate through a structured `AgentState`.

| State field | Purpose |
|---|---|
| `task_input` | Original issue description |
| `task_graph` | Planned repair tasks |
| `collected_evidence` | Retrieved source code |
| `impact_set` | Potentially affected tests |
| `draft_patches` | Generated candidate changes |
| `current_test_report` | Latest execution results |
| `reflection_notes` | Feedback from failed attempts |
| `verification_verdict` | Repair acceptance decision |
| `tokens_used` | Token consumption |
| `cost_usd` | Estimated inference cost |

[Explore agent implementation and algorithms →](docs/agents.md)

---

## Repository Intelligence

### 1. AST-Based Code Understanding

RepoPilot uses Python's Abstract Syntax Tree to extract structured
information from source files.

The indexing pipeline identifies:

- Functions and methods.
- Classes and inheritance relationships.
- Import dependencies.
- Function calls.
- Source locations.
- Code chunks and symbol identifiers.

This information supports repository search, dependency navigation
and evidence-grounded patch generation.

[Parser implementation](src/repopilot/indexing/parser.py)

### 2. Hybrid Code Retrieval

The retrieval pipeline combines two complementary search methods.

| Method | Purpose |
|---|---|
| BM25 | Matches identifiers, function names and distinctive source tokens |
| Vector search | Measures similarity between normalized code representations |

The default runtime uses feature hashing for local vector generation.

Results are combined using weighted reciprocal rank fusion.

$$
RRF(d) = \sum_{i=1}^{n}
\frac{w_i}{k + rank_i(d)}
$$

Where:

- $d$ represents a candidate code chunk.
- $w_i$ represents the retrieval method's weight.
- $k$ represents the fusion constant.
- $rank_i(d)$ represents the candidate's position in a ranked list.

The fused candidates are subsequently expanded through repository
graph relationships.

[Hybrid retrieval implementation](src/repopilot/retrieval/hybrid.py)

### 3. Dependency Navigation

The Navigator uses repository relationships to identify related
implementations and potentially affected tests.

Candidate ranking considers:

- Symbol-name relevance.
- Source-path overlap.
- Content similarity.
- Graph traversal distance.
- Existing retrieval scores.

[Navigator implementation](src/repopilot/agents/navigator.py)

### 4. Context Selection

Before requesting a repair, the Coder performs an additional
evidence-selection stage.

This stage includes:

- Explicit file and line reference prioritization.
- Production source prioritization.
- Reduced priority for bundled dependencies.
- Duplicate evidence removal.
- Test-context limits.
- Source line numbering.
- Prompt-size constraints.

These controls help concentrate the model's available context
on relevant implementation details.

[Repository indexing documentation →](docs/indexing.md)

---

## Evidence-Grounded Patch Generation

RepoPilot generates structured source edits tied to retrieved evidence.

Example model output:

```json
{
  "edits": [
    {
      "chunk_id": "calc.py:1-2",
      "start_line": 2,
      "end_line": 2,
      "replacement_lines": [
        "    return a + b"
      ]
    }
  ]
}
```

The patch generation engine validates the proposed edits before
constructing a unified diff.

Validation includes:

- Evidence chunk existence.
- Source path consistency.
- Original line-range validation.
- Overlapping edit detection.
- Base commit consistency.
- Python syntax validation.
- Detection of newly introduced unreachable statements.
- Indentation-related control-flow checks.

Candidate generation can return an empty edit list when the
available evidence does not justify a repair.

[Coder implementation](src/repopilot/agents/coder.py)

---

## Adaptive Model Routing

RepoPilot uses a two-tier inference strategy to manage model
capability and resource consumption.

| Tier | Model | Role |
|---|---|---|
| Primary | `openai/gpt-oss-20b` | Initial inference |
| Strong | `openai/gpt-oss-120b` | Escalation and complex repair attempts |

The router supports escalation based on:

- Empty model responses.
- Invalid JSON.
- Failed structured-output validation.
- Low confidence.
- Provider exceptions.
- Reflection loop progression.

Execution budgets constrain token consumption, estimated cost,
tool calls and repair iterations.

| Budget | Configured value |
|---|---:|
| Maximum tokens | 100,000 |
| Estimated cost threshold | $1.00 |
| Tool call limit | 30 |
| Reflection loop limit | 3 |

Limits are checked at execution boundaries.

[Model router](src/repopilot/llm/router.py) ·
[Routing configuration](configs/routing.yaml) ·
[Budget configuration](configs/budget.yaml)

---

## Sandboxed Execution and Verification

Generated changes are applied to temporary repository copies.

The Tester executes impacted tests first, followed by the full test
suite when applicable.

```mermaid
flowchart TD
    A[Candidate Patch] --> B[Temporary Workspace]
    B --> C[Apply Unified Diff]
    C --> D[Docker Execution]
    D --> E{Impacted Tests Pass?}

    E -->|Yes or unavailable| F[Full Test Suite]
    E -->|No| G[Failure Report]

    F --> H{Full Suite Passes?}

    H -->|No| G
    H -->|Yes| I[Verification Checks]

    G --> J{Retry Budget Available?}
    J -->|Yes| K[Reflection]
    K --> L[Revised Candidate]
    L --> B

    J -->|No| M[Reject Repair]

    I --> N{Approved?}
    N -->|Yes| O[Verified Patch]
    N -->|No| M
```

### Execution controls

- Docker-based test execution.
- Network isolation.
- Resource limits.
- Temporary workspaces.
- Execution timeouts.
- Configurable filesystem restrictions.
- Bounded repair iterations.

### Verification requirements

The standard repair runtime requires:

- A non-empty candidate patch.
- Successful full-suite execution.
- A non-empty test report.
- Required test coverage.
- Network isolation.
- Valid patch structure.
- Successful executable checks.
- An approved verification verdict.

The system withholds the final diff when the required checks fail.

[Sandbox implementation](src/repopilot/sandbox/runner.py) ·
[Verifier implementation](src/repopilot/agents/verifier.py)

---

## Evaluation and Results

RepoPilot has been evaluated across four complementary categories:

1. Automated software testing.
2. Repository retrieval evaluation.
3. Controlled synthetic repair.
4. Real-world issue resolution using SWE-bench Lite.

### Evaluation Summary

| Metric | Result |
|---|---:|
| Automated software tests | **249 passed** |
| Synthetic repair success | **5/5** |
| Observed synthetic regressions | **0/5** |
| Average synthetic repair time | **16.99 seconds** |
| Development issue resolution | **3/8 — 37.5%** |
| Held-out issue resolution | **3/12 — 25%** |
| Combined selected issue resolution | **6/20 — 30%** |
| Successful submitted V3 patches | **6/8 — 75%** |

### SWE-bench Lite

Candidate patches were evaluated using the official SWE-bench harness.

The experiment covers 20 selected issues across development and
held-out evaluation groups.

| Evaluation | Tasks | Patches | Resolved | Resolution |
|---|---:|---:|---:|---:|
| V1 development | 8 | 5 | 1 | 12.5% |
| V2 development | 8 | 4 | 2 | 25.0% |
| V3 development | 8 | 5 | 3 | 37.5% |
| V3 held-out | 12 | 3 | 3 | 25.0% |
| V3 combined | 20 | 8 | 6 | 30.0% |

Development-subset resolution improved from 12.5% to 37.5%
across three engineering iterations.

The held-out evaluation resolved three previously unseen issues.
All three submitted held-out patches passed official evaluation.

Issues without generated patches count as unresolved.

#### Successfully resolved issues

| Repository | Instance | Evaluation |
|---|---|---|
| Django | `django__django-11179` | Development |
| Scikit-learn | `scikit-learn__scikit-learn-13439` | Development |
| SymPy | `sympy__sympy-14774` | Development |
| Django | `django__django-13230` | Held-out |
| Django | `django__django-13447` | Held-out |
| Django | `django__django-13660` | Held-out |

#### Evaluation scope

These results cover selected tasks from SWE-bench Lite.
They do not represent a full-dataset benchmark score.

The eight development issues informed implementation improvements.
The twelve held-out issues were evaluated after freezing V3.

Nine of the twelve held-out issues came from Django, limiting
cross-repository generalization.

The independent prediction workflow uses repository indexing,
planning, retrieval, context expansion and patch generation.
External grading is performed by the official SWE-bench harness.

The full interactive reflection workflow is evaluated separately.

### Retrieval Evaluation

Four retrieval configurations were evaluated on nine selected tasks.

| Configuration | Recall@5 | Recall@10 |
|---|---:|---:|
| BM25 | **100.0%** | **100.0%** |
| Vector only | 66.7% | 88.9% |
| Hybrid rerank | 88.9% | 88.9% |
| Full Navigator | 77.8% | 77.8% |

BM25 achieved the highest file-level recall on this sample.

The evaluation also identified cases where relevant files were
retrieved but the required implementation lines were excluded
during context selection.

### Synthetic Repair Benchmark

| Task | Result | Execution time |
|---|---|---:|
| Percentage calculation | Resolved | 19.77s |
| Maximum selection | Resolved | 15.72s |
| Palindrome detection | Resolved | 15.90s |
| Average precision | Resolved | 17.09s |
| Shipping boundary | Resolved | 16.46s |

All five controlled defects were resolved with no observed regressions.

### Feedback-Assisted Repair

A separate Flask repair experiment evaluated the reflection mechanism
using failure information from an earlier official evaluation.

The revised candidate successfully resolved the issue.

This experiment is excluded from the development and held-out
resolution metrics because external evaluation feedback informed
the retry.

### Evaluation Artifacts

| Artifact | Description |
|---|---|
| [Evaluation report](eval/reports/benchmark_summary.md) | Methodology, results and limitations |
| [Retrieval results](eval/reports/results.md) | Retrieval configuration comparison |
| [Synthetic results](eval/reports/repair_results.json) | Individual repair outcomes |
| [V2 evaluation](eval/reports/swebench/repopilot-v2.json) | Official V2 results |
| [V3 evaluation](eval/reports/swebench/repopilot-v3.json) | Official development results |
| [Held-out evaluation](eval/reports/swebench/repopilot-unseen-v3.json) | Official unseen-task results |
| [Held-out task list](eval/unseen_v3.txt) | Fixed evaluation selection |

---

## Web Dashboard

The React dashboard provides an interface for managing and
inspecting repository repair jobs.

| Feature | Description |
|---|---|
| Dashboard | Repair statistics and execution summaries |
| New Repair | Repository selection and issue submission |
| Agent Workflow | Interactive visualization of agent execution |
| Live Monitoring | Real-time updates through Server-Sent Events |
| Patch Review | Syntax-highlighted unified diff inspection |
| Repair History | Persistent execution records |
| Benchmarks | Retrieval and repair evaluation results |
| Settings | System configuration and status |
| Theme Support | Light, dark and system appearance |

The dashboard communicates with FastAPI and stores repair history
using SQLite.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Programming languages | Python, TypeScript |
| AI orchestration | LangGraph |
| LLM inference | Groq, GPT-OSS |
| Code analysis | Python AST, symbol graphs |
| Retrieval | BM25, feature hashing, cosine similarity, RRF |
| Backend | FastAPI, Pydantic, SQLAlchemy |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Visualization | React Flow, Recharts |
| Code inspection | Monaco Editor |
| Persistence | SQLite |
| Live communication | Server-Sent Events |
| Tool integration | Model Context Protocol |
| Execution | Docker |
| Testing | Pytest |
| Evaluation | SWE-bench Lite |
| Continuous integration | GitHub Actions |

---

## Quick Start

### Prerequisites

- Python 3.14 recommended.
- Node.js 24.
- Git.
- Docker with Linux container support.
- Groq API key for live inference.

### 1. Clone the repository

```powershell
git clone https://github.com/yogeshsikhwal77/RepoPilot.git

cd RepoPilot
```

### 2. Install backend dependencies

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev,eval]"
```

### 3. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Update `.env`:

```env
LLM_PROVIDER=groq
REPOPILOT_PROFILE=groq_free
GROQ_API_KEY=your_groq_api_key
```

Keep API credentials outside version control.

### 4. Build the Docker sandbox

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .

python scripts/test_docker_sandbox.py
```

### 5. Create the demo repository

```powershell
python scripts/create_demo_repo.py
```

### 6. Build the frontend

```powershell
cd frontend

npm ci

npm run build

cd ..
```

### 7. Start the application

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

| Service | Address |
|---|---|
| Dashboard | http://127.0.0.1:8000 |
| API documentation | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/api/health |
| Benchmark API | http://127.0.0.1:8000/api/benchmarks |

[Read the complete installation and usage guide →](docs/usage.md)

---

## Command-Line Usage

The CLI supports repair generation independently of the dashboard.

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation. Preserve existing validation and tests." --output ./artifacts/discount_fix.patch
```

### Arguments

| Argument | Description |
|---|---|
| `--repo` | Local Python repository |
| `--issue` | Issue description |
| `--output` | Optional destination for a verified patch |

The output file must be outside the target repository and must
not already exist.

### Review generated changes

```powershell
Get-Content ./artifacts/discount_fix.patch
```

Check patch applicability before applying it:

```powershell
git -C ./demo_repo apply --check ../artifacts/discount_fix.patch
```

---

## Project Structure

```text
RepoPilot/
├── .github/
│   └── workflows/          # Continuous integration
├── configs/                # Agent, retrieval and routing settings
├── docker/                 # Sandbox image definition
├── docs/                   # Technical documentation
├── eval/
│   ├── baselines/          # Evaluation baselines
│   ├── datasets/           # Task definitions
│   └── reports/            # Published benchmark results
├── frontend/
│   └── src/
│       ├── api/            # Backend communication
│       ├── components/     # Dashboard and workflow components
│       ├── pages/          # Benchmark and settings views
│       └── types/          # TypeScript contracts
├── scripts/                # Demo and validation scripts
├── src/
│   └── repopilot/
│       ├── agents/         # Seven specialized agents
│       ├── api/            # FastAPI application and services
│       ├── indexing/       # AST, BM25 and vector indexes
│       ├── llm/            # Model clients, prompts and routing
│       ├── mcp/            # Tool integration
│       ├── orchestrator/   # Agent state and execution graph
│       ├── retrieval/      # Hybrid retrieval and graph expansion
│       ├── sandbox/        # Isolated test execution
│       ├── cli.py          # Command-line interface
│       └── runtime.py      # Runtime construction
├── tests/                  # Unit and integration tests
├── .env.example
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Testing

### Automated test suite

```powershell
python -m pytest tests -q
```

Recorded validation result:

```text
249 passed
```

### Sandbox validation

```powershell
python scripts/test_docker_sandbox.py
```

### Live inference validation

```powershell
python scripts/test_live_llm.py
```

### Frontend validation

```powershell
cd frontend

npm ci
npm run lint
npm run build
```

### Continuous integration

GitHub Actions validates:

- Python dependency installation.
- Dependency consistency.
- Backend unit and integration tests.
- Frontend dependency installation.
- Frontend linting.
- Production build.
- Frontend dependency audit.

[View CI workflow](.github/workflows/ci.yml)

---

## Engineering Decisions

| Decision | Motivation |
|---|---|
| Hybrid retrieval | Combine identifier matching with vector-based source similarity |
| Symbol graphs | Capture relationships across functions, classes and files |
| Structured edits | Support deterministic patch construction and validation |
| Explicit source numbering | Reduce incorrect line-range selection |
| Adaptive model routing | Escalate difficult requests while controlling inference usage |
| Docker isolation | Reduce the risks of executing repository tests |
| Bounded reflection | Prevent uncontrolled repair iterations |
| Full-suite verification | Detect regressions beyond initially affected tests |
| SQLite persistence | Support lightweight local execution history |
| Server-Sent Events | Stream agent progress through a simple HTTP interface |
| Held-out evaluation | Measure performance on issues excluded from development |

---

## Known Limitations

- Repository analysis primarily supports Python.
- Retrieval can miss relevant implementations in large codebases.
- Context selection can exclude important source lines.
- Generated patches may contain semantic errors despite passing
  syntax validation.
- Complex multi-file repairs remain challenging.
- Live inference depends on provider availability and rate limits.
- Target repositories may require customized sandbox dependencies.
- Current real-world evaluation covers a small, selected dataset.
- The dashboard is intended for local, single-user operation.
- Repository tests cannot establish correctness for every possible
  input or execution path.

The held-out evaluation identified candidate generation and
implementation localization as important areas for further research.

---

## Security and Privacy

RepoPilot processes source code and executes generated changes
against repository tests.

- Repository evidence may be transmitted to the configured LLM provider.
- API credentials must remain outside version control.
- Repository tests execute in isolated Docker environments during
  standard repair operation.
- Generated patches should be reviewed before integration.
- Docker isolation reduces execution risk without eliminating it.
- Public deployment requires additional authentication, authorization
  and infrastructure hardening.

Use repositories that you are authorized to analyze and share
with the configured inference provider.

---

## Documentation

| Document | Contents |
|---|---|
| [Installation and Usage](docs/usage.md) | Installation, configuration, CLI, dashboard and troubleshooting |
| [System Architecture](docs/architecture.md) | Runtime architecture, state management and repair lifecycle |
| [Agent Internals](docs/agents.md) | Agent responsibilities, algorithms, model routing and evidence selection |
| [Repository Indexing](docs/indexing.md) | AST parsing, BM25, embeddings, symbol graphs and coverage mapping |
| [Evaluation Report](eval/reports/benchmark_summary.md) | Benchmark methodology, experiments, results and limitations |

---

## Future Work

- Improve function-level source localization.
- Investigate retrieval recovery when initial evidence is insufficient.
- Improve complex multi-file repair.
- Expand independent benchmark coverage.
- Strengthen semantic patch validation.
- Evaluate additional embedding and reranking strategies.
- Extend repository analysis to additional programming languages.

---

## Contributors

RepoPilot was developed collaboratively as an AI engineering project
exploring automated software repair, repository intelligence and
agent-based execution.

See the [contributor history](https://github.com/yogeshsikhwal77/RepoPilot/graphs/contributors)
for contributions and the
[initial development roadmap](docs/initial-roadmap.md)
for the original project design.

---

<div align="center">

**RepoPilot**

Repository Intelligence · Multi-Agent Reasoning · Verified Code Repair

</div>
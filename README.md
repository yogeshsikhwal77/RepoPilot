<div align="center">

# RepoPilot

### Multi-Agent AI System for Automated Software Repair

An AI-powered coding system that analyzes Python repositories,
locates relevant source code, generates evidence-grounded patches
and verifies repairs through Docker-isolated testing.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-1C3C3C?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Sandbox-2496ED?style=flat-square&logo=docker&logoColor=white)

![Tests](https://img.shields.io/badge/Tests-253%20Passed-22C55E?style=flat-square)
![Agents](https://img.shields.io/badge/AI%20Agents-7-8B5CF6?style=flat-square)
![Evaluation](https://img.shields.io/badge/Evaluation-SWE--bench%20Lite-F59E0B?style=flat-square)

[Technical Documentation (PDF)](docs/RepoPilot_Technical_Documentation.pdf) ·
[Quick Start](#quick-start) ·
[Architecture](#system-architecture) ·
[Demo](#repair-demonstration) ·
[Benchmarks](#evaluation-results) ·
[Documentation](#documentation)

</div>

---

![RepoPilot Dashboard](docs/images/dashboard.png)

## Overview

Fixing a software defect requires more than generating a piece of code. A developer must understand the issue, locate the relevant implementation, identify dependencies, preserve existing behavior and verify the proposed changes.

RepoPilot automates this workflow through seven specialized agents coordinated by LangGraph.

Given a Python repository and a natural-language issue description, RepoPilot builds a searchable representation of the codebase, retrieves relevant source evidence, generates a candidate patch and evaluates it inside an isolated Docker environment.

When tests fail, a reflection agent analyzes the failure and provides feedback for another repair attempt within a bounded execution budget.

The resulting patch is presented for human review through a web dashboard or command-line interface. The original repository remains unchanged.

## Key Features

| Capability | Implementation |
|---|---|
| Multi-agent orchestration | Seven specialized agents coordinated through LangGraph |
| Repository understanding | Python AST parsing, symbol extraction and dependency graphs |
| Hybrid retrieval | BM25, vector similarity and Reciprocal Rank Fusion |
| Context selection | Graph expansion, relevance reranking and source citations |
| Patch generation | Structured source edits converted into unified diffs |
| Automated testing | Impacted-test selection and full-suite execution |
| Self-correction | Failure analysis and bounded reflection loops |
| Verification | Deterministic validation and LLM-assisted review |
| Execution isolation | Docker-based testing in temporary workspaces |
| Observability | Agent timelines, token usage, execution metrics and live events |
| Code review | Interactive split diff viewer and downloadable patches |
| Evaluation | Synthetic repair benchmarks and SWE-bench Lite evaluation |

## Repair Demonstration

The following example demonstrates a complete repair performed through the RepoPilot dashboard.

### 1. Submit an issue

Select a local Python repository and describe the observed defect.

> Customers are incorrectly charged a shipping fee when their order value is exactly ₹5,000. Orders worth ₹5,000 or more should qualify for free shipping after discounts have been applied. Preserve existing discount validation and shipping charges for smaller orders.

![New repair interface](docs/images/new-repair.png)

### 2. Monitor agent execution

RepoPilot plans the repair, retrieves relevant source code, analyzes dependencies, generates a candidate patch and executes the repository's tests.

![Agent execution workflow](docs/images/agent-workflow.png)

### 3. Review the verified patch

The system identifies a boundary-condition error in `orders/shipping.py`.

```diff
 def shipping_fee(subtotal):
-    if subtotal > 5000:
+    if subtotal >= 5000:
         return 0

     return 499
```

![Verified patch review](docs/images/patch-review.png)

### Execution results

| Metric | Result |
|---|---:|
| Files changed | 1 |
| Lines added | 1 |
| Lines removed | 1 |
| Tests passed | 6/6 |
| Tokens consumed | 6,219 |
| Tool calls | 5 |
| Execution time | 20.6 seconds |
| Reflection loops | 0 |
| Docker isolation | Enabled |
| Final status | **Verified** |

The candidate corrected the reported defect while preserving the existing discount validation and test suite.

This is a recorded demonstration using a controlled multi-file Python project.

## System Architecture

RepoPilot separates repository analysis, agent orchestration, model inference and isolated execution into independent components.

```mermaid
flowchart TD
    A[User Issue] --> B{Interface}

    B --> C[React Dashboard]
    B --> D[CLI]

    C --> E[FastAPI Backend]

    D --> F[Repair Runtime]
    E --> F

    F --> G[Repository Indexing]

    G --> H[AST Parser]
    G --> I[Symbol Graph]
    G --> J[Test Coverage Map]

    H --> K[BM25 Index]
    H --> L[Vector Index]

    K --> M[Hybrid Retrieval]
    L --> M
    I --> M

    M --> N[LangGraph Orchestrator]
    J --> N

    N --> O[Agent Pipeline]

    O --> P[LLM Router]
    O --> Q[Docker Sandbox]

    O --> R[Verification]

    R --> S[Candidate Patch]
    R --> T[Test Report]

    E --> U[(SQLite)]
    U --> V[Execution History]

    classDef interface fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    classDef retrieval fill:#cffafe,stroke:#06b6d4,color:#164e63
    classDef execution fill:#dcfce7,stroke:#22c55e,color:#14532d
    classDef intelligence fill:#fef3c7,stroke:#f59e0b,color:#78350f

    class C,D,E interface
    class G,H,I,J,K,L,M retrieval
    class Q,R,S,T execution
    class N,O,P intelligence
```

[Explore the system architecture →](docs/architecture.md)

## Multi-Agent Workflow

Each agent has a specific responsibility and exchanges information through a shared `AgentState`.

| Agent | Responsibility | Output |
|---|---|---|
| **Planner** | Interpret the issue and decompose repair tasks | Repair plan |
| **Retriever** | Search the indexed repository | Source evidence |
| **Navigator** | Analyze dependencies and identify affected tests | Expanded evidence and impact set |
| **Coder** | Generate evidence-grounded modifications | Candidate patches |
| **Tester** | Execute candidate changes in Docker | Test report |
| **Reflector** | Diagnose unsuccessful repair attempts | Corrective feedback |
| **Verifier** | Validate patch integrity and correctness | Verification verdict |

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

    H --> K{Approved?}

    K -->|Yes| L[Verified Patch]
    K -->|No| M[Rejected Candidate]

    classDef agent fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    classDef success fill:#dcfce7,stroke:#22c55e,color:#14532d
    classDef failure fill:#fee2e2,stroke:#ef4444,color:#7f1d1d
    classDef decision fill:#fef3c7,stroke:#f59e0b,color:#78350f

    class B,C,D,E,F,H,J agent
    class L success
    class M failure
    class G,I,K decision
```

The Planner, Coder, Reflector and Verifier use LLM inference. Retrieval, graph navigation and test execution primarily use deterministic operations.

Execution budgets limit token consumption, model costs, tool calls and reflection iterations.

[Explore agent responsibilities and implementation →](docs/agents.md)

## Repository Intelligence

RepoPilot uses retrieval-augmented generation (RAG) to select relevant source evidence from the target repository.

### Retrieval pipeline

```mermaid
flowchart LR
    A[Source Code] --> B[AST Parsing]
    B --> C[Code Chunks]

    C --> D[BM25]
    C --> E[Vector Search]

    D --> F[Rank Fusion]
    E --> F

    F --> G[Graph Expansion]
    G --> H[Reranking]
    H --> I[Source Evidence]
```

### Core techniques

| Technique | Purpose |
|---|---|
| AST parsing | Extract functions, classes, imports and source locations |
| Code chunking | Create searchable source units with line references |
| BM25 | Retrieve exact identifiers and relevant terminology |
| Vector similarity | Compare numerical representations of source chunks |
| Reciprocal Rank Fusion | Combine independent retrieval rankings |
| Symbol graphs | Discover related definitions and dependencies |
| Reranking | Prioritize candidates using code-specific relevance signals |
| Test impact analysis | Identify potentially affected tests |

The standard runtime uses lightweight feature-hashing embeddings. The indexing layer also supports an optional learned embedding backend.

Retrieved evidence retains file paths, chunk identifiers and source line ranges, allowing the Coder to generate traceable modifications.

[Explore retrieval algorithms and indexing →](docs/retrieval.md)

## Patch Generation and Verification

RepoPilot generates structured edits referencing retrieved source locations.

For example:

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

The application validates the edit ranges and constructs a unified diff.

Candidate patches then undergo multiple verification stages.

- Source citation and line-range validation
- Overlapping edit detection
- Patch applicability checks
- Python syntax validation
- Temporary workspace execution
- Impacted and full-suite testing
- Docker isolation checks
- LLM-assisted correctness review

A verified candidate is made available for inspection and download.

RepoPilot does not automatically commit, merge or deploy generated changes.

## Evaluation Results

RepoPilot is evaluated across repository retrieval, controlled software defects and real-world open-source issues.

![Benchmark results](docs/images/benchmarks.png)

### SWE-bench Lite

Candidate patches were evaluated using the official SWE-bench evaluation harness.

| Experiment | Attempted | Submitted | Resolved | Resolution rate |
|---|---:|---:|---:|---:|
| V1 Development | 8 | 5 | 1 | 12.5% |
| V2 Development | 8 | 4 | 2 | 25.0% |
| V3 Development | 8 | 5 | 3 | 37.5% |
| **V3 Held-out** | **12** | **3** | **3** | **25.0%** |

The development experiments reused the same eight issues to evaluate changes to retrieval, context selection and patch generation.

The held-out evaluation used twelve additional issues selected from locally available repositories using a fixed random seed.

All three submitted held-out patches passed the official harness. The remaining nine tasks produced no submitted patch and were counted as unresolved.

Across both V3 groups, RepoPilot resolved six of twenty distinct issues.

> **Evaluation scope**
>
> These results cover selected subsets of the 300-instance SWE-bench Lite test split. They are not a full SWE-bench leaderboard result. The held-out sample contains nine Django issues, which limits generalization across repositories.

### Successfully resolved open-source issues

| Repository | Instance | Issue |
|---|---|---|
| Django | `django__django-11179` | Primary key handling after object deletion |
| Scikit-learn | `scikit-learn__scikit-learn-13439` | Pipeline length support |
| SymPy | `sympy__sympy-14774` | LaTeX printing of inverse trigonometric functions |
| Django | `django__django-13660` | Shell command execution |
| Django | `django__django-13447` | Admin application list context |
| Django | `django__django-13230` | Syndication item comments |

<details>
<summary><strong>View SWE-bench repair history</strong></summary>

<br>

![SWE-bench repair history](docs/images/swebench-history.png)

The dashboard provides expandable benchmark entries containing issue descriptions, recorded outcomes, generated patches and available execution metrics.

</details>

### Retrieval performance

File-level retrieval was evaluated on nine selected SWE-bench Lite tasks.

| Configuration | Recall@5 | Recall@10 |
|---|---:|---:|
| BM25 only | **100.0%** | **100.0%** |
| Vector only | 66.7% | 88.9% |
| Hybrid rerank | 88.9% | 88.9% |
| Full Navigator | 77.8% | 77.8% |

BM25 achieved the highest file recall on this sample. The results highlight the importance of exact identifier matching and the need to evaluate retrieval strategies independently.

### Synthetic repair benchmark

Five controlled Python repositories were evaluated using visible and hidden tests.

| Metric | Result |
|---|---:|
| Tasks attempted | 5 |
| Tasks resolved | 5 |
| Resolution rate | 100% |
| Observed regressions | 0 |
| Average CLI execution time | 16.99s |

The synthetic benchmark includes arithmetic errors, incorrect selection logic, precision issues and boundary-condition defects.

### Software validation

| Check | Recorded result |
|---|---|
| Automated backend tests | 253 passed |
| Frontend production build | Passed |
| Frontend lint | 0 errors, 0 warnings |
| Live calculator demonstration | 7/7 tests passed |
| Live order system demonstration | 6/6 tests passed |

Automated implementation tests, synthetic repairs and SWE-bench results measure different aspects of the system.

[Read the complete evaluation methodology and failure analysis →](docs/evaluation.md)

## Technology Stack

| Category | Technologies |
|---|---|
| Programming languages | Python, TypeScript |
| Agent orchestration | LangGraph |
| LLM inference | Groq, GPT-OSS models |
| Model integration | OpenAI-compatible client, configurable routing |
| Repository analysis | Python AST, symbol dependency graphs |
| Information retrieval | BM25, vector similarity, Reciprocal Rank Fusion |
| Data processing | NumPy, Pydantic |
| Backend | FastAPI, Uvicorn |
| Database | SQLite, SQLAlchemy |
| Frontend | React 19, TypeScript, Vite |
| UI and visualization | Tailwind CSS, React Flow, Recharts, Monaco Editor |
| Isolated execution | Docker |
| Testing and evaluation | pytest, SWE-bench Lite |

## Quick Start

### Prerequisites

- Python 3.10 or later
- Git
- Docker
- Node.js and npm
- Groq API key

The following commands use Windows PowerShell.

### 1. Clone the repository

```powershell
git clone https://github.com/yogeshsikhwal77/RepoPilot.git

cd RepoPilot
```

### 2. Install dependencies

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

python -m pip install -e ".[dev,eval]"
```

### 3. Configure the environment

```powershell
Copy-Item .env.example .env
```

Update `.env` with your API credentials.

```dotenv
LLM_PROVIDER=groq
REPOPILOT_PROFILE=groq_free
GROQ_API_KEY=your_actual_api_key
```

Obtain an API key from the [Groq Console](https://console.groq.com/keys).

### 4. Build the Docker sandbox

Start Docker Desktop and run:

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .
```

### 5. Build the frontend

```powershell
cd frontend

npm ci

npm run build

cd ..
```

### 6. Launch RepoPilot

```powershell
python scripts/create_demo_repo.py

python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

Open the dashboard at [http://127.0.0.1:8000](http://127.0.0.1:8000).

| Interface | Address |
|---|---|
| Dashboard | http://127.0.0.1:8000 |
| Repair history | http://127.0.0.1:8000/history |
| Benchmarks | http://127.0.0.1:8000/benchmarks |
| API documentation | http://127.0.0.1:8000/docs |

[Full installation and troubleshooting guide →](docs/setup.md)

## Command-Line Usage

Run a repair directly from the terminal.

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation while preserving existing validation and tests." --output ./artifacts/discount_fix.patch
```

The example repository contains an incorrect discount calculation.

```diff
-    return price + discount
+    return price - discount
```

A successful repair produces a verified candidate patch that can be reviewed before application.

View available options:

```powershell
repopilot fix --help
```

[Read the complete usage guide →](docs/usage.md)

## Project Structure

```text
RepoPilot/
├── configs/                 # Model routing and retrieval configuration
├── docker/                  # Sandbox image configuration
├── docs/                    # Technical documentation and screenshots
├── eval/                    # Evaluation pipelines and benchmark reports
├── frontend/                # React and TypeScript dashboard
├── scripts/                 # Setup and development utilities
├── src/
│   └── repopilot/
│       ├── agents/          # Seven specialized repair agents
│       ├── api/             # FastAPI routes and background workers
│       ├── indexing/        # AST parsing and repository indexes
│       ├── llm/             # Model providers, routing and prompts
│       ├── mcp/             # Tool integration modules
│       ├── orchestrator/    # LangGraph workflow and shared state
│       ├── retrieval/       # Search, ranking and context expansion
│       ├── sandbox/         # Docker execution and resource limits
│       ├── cli.py           # Command-line interface
│       └── runtime.py       # Repair runtime initialization
├── tests/                   # Automated test suite
├── .env.example             # Environment variable template
├── pyproject.toml           # Python project configuration
├── CONTRIBUTING.md
└── README.md
```

## Documentation

The complete technical documentation covers RepoPilot's architecture,
multi-agent workflow, retrieval algorithms, implementation,
repair examples and benchmark results.

**[Read the complete technical documentation (PDF)](docs/RepoPilot_Technical_Documentation.pdf)**

### Detailed Guides

| Document | Contents |
|---|---|
| [Architecture](docs/architecture.md) | System architecture and end-to-end execution |
| [Agents](docs/agents.md) | Seven agents, responsibilities and orchestration |
| [Retrieval](docs/retrieval.md) | AST parsing, BM25, vector search and graph navigation |
| [Setup](docs/setup.md) | Installation, configuration and dependencies |
| [Usage](docs/usage.md) | CLI, dashboard, API and repair walkthrough |
| [Evaluation](docs/evaluation.md) | Benchmark methodology, results and limitations |
| [Contributing](CONTRIBUTING.md) | Development and contribution guidelines |

## Testing

Run the automated backend test suite:

```powershell
python -m pytest tests -q
```

Validate the frontend:

```powershell
cd frontend

npm run lint

npm run build
```

### Evaluation artifacts

- [Retrieval benchmark results](eval/reports/results.md)
- [Synthetic repair results](eval/reports/repair_results.json)
- [SWE-bench evaluation summary](eval/reports/benchmark_summary.md)
- [V2 development report](eval/reports/swebench/repopilot-v2.json)
- [V3 development report](eval/reports/swebench/repopilot-v3.json)
- [V3 held-out report](eval/reports/swebench/repopilot-unseen-v3.json)

## Limitations

RepoPilot is an experimental software repair system with several current limitations.

- Repository analysis primarily targets Python projects.
- Static dependency analysis may miss dynamic relationships.
- The default hashing-based vector representation has limited semantic understanding.
- Large repositories can introduce irrelevant evidence or incomplete model context.
- Generated patches depend on the available source evidence and model behavior.
- Docker execution requires compatible project dependencies.
- Passing tests and technical verification cannot guarantee correctness for every possible input.
- Current SWE-bench results cover a limited evaluation sample.

The largest observed failure category in the V3 evaluation was missing candidate patches. Twelve of twenty attempted issues produced no submitted patch, highlighting opportunities to improve context selection and edit generation.

## Security and Privacy

RepoPilot is designed for local development and experimentation.

- Candidate patches are tested in temporary repository copies.
- Live repair workflows require Docker-isolated testing.
- The original source repository remains unchanged during candidate evaluation.
- Generated patches require manual review before application.
- API credentials should remain in local environment files.

Selected source code and issue descriptions are transmitted to the configured LLM provider. Use repositories you are authorized to process and review their contents for sensitive information.

## Future Work

- Improve source retrieval and final context selection.
- Evaluate learned code embeddings.
- Increase successful patch generation across complex repositories.
- Expand evaluation to larger and more diverse SWE-bench subsets.
- Reduce unnecessary token consumption.
- Improve support for multi-file and dependency-heavy repairs.

## Contributing

Contributions, bug reports and technical feedback are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, testing requirements and contribution guidelines.

## Acknowledgements

RepoPilot builds on several open-source projects and research efforts.

- [LangGraph](https://github.com/langchain-ai/langgraph) — Agent orchestration
- [SWE-bench](https://github.com/SWE-bench/SWE-bench) — Software engineering evaluation
- [FastAPI](https://github.com/fastapi/fastapi) — Backend API
- [React Flow](https://github.com/xyflow/xyflow) — Interactive workflow visualization
- [Monaco Editor](https://github.com/microsoft/monaco-editor) — Source code and patch inspection
- [Docker](https://www.docker.com/) — Containerized execution

## Contributors

RepoPilot was developed collaboratively by two students exploring
multi-agent AI systems, repository intelligence and automated
software engineering.

| Contributor | Key contributions |
|---|---|
| [Yogesh Sikhwal](https://github.com/yogeshsikhwal77) | BM25 indexing, embeddings, agent development, LangGraph orchestration, LLM integration, CLI, web application, SWE-bench evaluation and documentation |
| [Vibhav J](https://github.com/Vibhav-j) | AST parsing, symbol graphs, hybrid retrieval, Retriever agent, agent infrastructure, MCP client, sandbox implementation and evaluation utilities |

[View contribution history](https://github.com/yogeshsikhwal77/RepoPilot/graphs/contributors)

---

<div align="center">

**RepoPilot**

Repository Intelligence · Multi-Agent Reasoning · Automated Software Repair

</div>
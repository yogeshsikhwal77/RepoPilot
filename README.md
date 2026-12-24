# RepoPilot

**An evidence-grounded, multi-agent repository repair system with sandboxed execution and verified patch generation.**

RepoPilot analyzes Python repositories, retrieves relevant source
evidence, generates repair patches, executes tests inside Docker,
and iteratively improves failed candidates through reflection.

A React dashboard provides live agent execution monitoring,
repair history, patch inspection, system status, and benchmark results.

## Evaluation

| Metric | Result |
|---|---:|
| Automated software tests | 249 passed |
| Synthetic repair benchmark | 5/5 resolved |
| Synthetic regressions | 0/5 |
| Average synthetic repair time | 16.99 seconds |
| V3 development subset | 3/8 resolved (37.5%) |
| V3 held-out subset | 3/12 resolved (25%) |
| Feedback-assisted Flask experiment | Resolved separately |

RepoPilot submitted patches for three of the twelve held-out issues. All three passed the official SWE-bench harness. The nine issues without patches count as unresolved. Nine of the twelve tasks came from Django, so results may differ on other repositories.

See the [evaluation report](eval/reports/benchmark_summary.md)
for methodology, results, and limitations.

## Architecture

The CLI and the web dashboard share a Python repair runtime. The dashboard
submits work through FastAPI. The CLI calls the runtime directly.

```mermaid
flowchart TD
    A[React dashboard] --> B[FastAPI worker]
    B --> C[Build repository index]
    D[CLI] --> C
    C --> E[Planner]
    E --> F[Retriever then Navigator]
    F --> G[Coder]
    G --> H[Docker Tester]
    H -->|Failure with retries left| I[Reflector]
    I --> G
    H -->|Pass or retry limit reached| J[Verifier]
    J -->|Approved and tests passed| K[Report with patch]
    J -->|Rejected| L[Report without patch]
```

[Trace a complete repair](docs/architecture.md) through the seven agents,
including retrieval, failed tests, retries and the final verification checks.
The [SWE-bench prediction workflow](docs/architecture.md#how-benchmark-predictions-differ)
uses external grading.

[Explore the seven agents](docs/agents.md) with a ranking example, an edit
example and a guide to diagnosing failed repairs.

## Core engineering features

- Python AST parsing and source context expansion
- Symbol and dependency graphs
- BM25 and vector retrieval with reciprocal rank fusion
- Production-first evidence ranking
- Structured LLM output validation
- Adaptive model routing
- Python syntax and unreachable-code checks
- Cross-platform patch generation
- Docker-based test execution with network isolation
- Full-suite verification
- SQLite-backed repair history
- Server-Sent Events for live agent monitoring
- Interactive agent workflow visualization
- Monaco-based patch inspection
- Light, dark, and system themes

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Visualization | React Flow, Recharts, Monaco Editor |
| API | FastAPI, SQLAlchemy, SQLite |
| Orchestration | LangGraph |
| LLM | Groq, GPT-OSS models |
| Retrieval | BM25, vector search, AST graphs |
| Execution | Docker |
| Evaluation | Pytest, SWE-bench Lite |

## Local setup

Requirements:

- Python 3.14 (validated development environment)
- Node.js 24
- Git
- Docker with Linux container support
- Groq API key for live repairs

### Backend

```powershell
git clone https://github.com/yogeshsikhwal77/RepoPilot.git
cd RepoPilot

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev,eval]"
```

Create `.env` from `.env.example` and configure:

```env
LLM_PROVIDER=groq
REPOPILOT_PROFILE=groq_free
GROQ_API_KEY=your_key_here
```

Do not commit your actual API key.

### Docker sandbox

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .
python scripts/test_docker_sandbox.py
```

### Demo repository

```powershell
python scripts/create_demo_repo.py
```

### Frontend

```powershell
cd frontend
npm ci
npm run build
cd ..
```

### Start RepoPilot

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

Open:

- Dashboard: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

The backend serves the built frontend directly.
A separate Vite server is not required.

## Example repair

Select `demo_repo` in the dashboard and submit:

> Customers are being charged more when a discount is applied.
> Fix the pricing calculation while preserving input validation.
> Do not modify tests.

RepoPilot generates and evaluates a candidate patch.
The original repository remains unchanged.

### CLI

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation. Preserve validation and tests." --output ./artifacts/discount_fix.patch
```

## Project structure

```text
RepoPilot/
├── configs/
├── docker/
├── eval/
│   └── reports/
├── frontend/
├── scripts/
├── src/repopilot/
│   ├── agents/
│   ├── api/
│   ├── indexing/
│   ├── llm/
│   ├── mcp/
│   ├── orchestrator/
│   ├── retrieval/
│   ├── sandbox/
│   └── verification/
├── tests/
├── docs/
├── pyproject.toml
└── README.md
```

## Testing

```powershell
python -m pytest tests -q
python scripts/test_docker_sandbox.py
```

## Limitations

- Primarily focused on Python repositories.
- Independent real-world evaluation covers a small task subset.
- All three held-out resolutions came from Django.
- Live repair depends on model availability and provider limits.
- Docker environments must contain the dependencies required
  by the target repository.
- Source evidence is sent to the configured LLM provider.
- Verification against existing tests does not guarantee that
  every possible defect has been eliminated.
- The dashboard is intended for local single-user operation,
  not unauthenticated public deployment.

## Contributors

Developed collaboratively by the RepoPilot project team.

See the [initial development roadmap](docs/initial-roadmap.md)
for the original project design and responsibilities.
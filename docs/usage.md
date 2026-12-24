# Installation and Usage Guide

RepoPilot is a multi-agent AI system that analyzes Python repositories,
generates candidate repairs, executes tests in an isolated Docker
environment, and verifies proposed changes.

This guide covers local installation, configuration, dashboard usage,
command-line execution, testing, and troubleshooting.

## Table of Contents

- [Prerequisites](#1-prerequisites)
- [Clone the Repository](#2-clone-the-repository)
- [Backend Installation](#3-backend-installation)
- [Environment Configuration](#4-environment-configuration)
- [Docker Sandbox](#5-docker-sandbox)
- [Demo Repository](#6-demo-repository)
- [Frontend Installation](#7-frontend-installation)
- [Start RepoPilot](#8-start-repopilot)
- [Dashboard Usage](#9-dashboard-usage)
- [Command-Line Interface](#10-command-line-interface)
- [Configuration](#11-configuration)
- [Testing](#12-testing)
- [Benchmark Evaluation](#13-benchmark-evaluation)
- [Troubleshooting](#14-troubleshooting)
- [Security Considerations](#15-security-considerations)

---

## 1. Prerequisites

Install the following software before running RepoPilot.

| Dependency | Recommended version | Purpose |
|---|---|---|
| Python | 3.14 | Backend and AI runtime |
| Node.js | 24 | Frontend development and build |
| npm | 11 | Frontend package management |
| Git | Recent stable version | Repository and patch management |
| Docker | Linux container support | Isolated test execution |
| Groq API key | Active API access | Live model inference |

The primary development environment uses Windows, PowerShell,
Docker Desktop and WSL2 Ubuntu.

Official SWE-bench evaluation is performed separately inside WSL2.

### Verify installation

```powershell
python --version
node --version
npm --version
git --version
docker --version
```

Check that the Docker engine is running:

```powershell
docker info
```

---

## 2. Clone the Repository

```powershell
git clone https://github.com/yogeshsikhwal77/RepoPilot.git

cd RepoPilot
```

Run the following commands from the repository root unless a
different working directory is specified.

---

## 3. Backend Installation

### Create a virtual environment

```powershell
python -m venv .venv
```

### Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source .venv/bin/activate
```

### Install dependencies

For development and evaluation:

```powershell
python -m pip install --upgrade pip

python -m pip install -e ".[dev,eval]"
```

The editable installation makes local source changes available
without reinstalling the package.

Dependencies are defined in [pyproject.toml](../pyproject.toml).

| Installation | Purpose |
|---|---|
| `pip install -e .` | Core application |
| `pip install -e ".[dev]"` | Development and testing |
| `pip install -e ".[dev,eval]"` | Full development and evaluation environment |

### Verify dependencies

```powershell
python -m pip check
```

Verify the command-line interface:

```powershell
repopilot --help
```

---

## 4. Environment Configuration

Create a local `.env` file from the supplied template.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux or macOS:

```bash
cp .env.example .env
```

Skip this step if an existing `.env` file is already configured.

Configure the following variables:

```env
LLM_PROVIDER=groq
REPOPILOT_PROFILE=groq_free
GROQ_API_KEY=your_groq_api_key
```

### Environment variables

| Variable | Description |
|---|---|
| `LLM_PROVIDER` | Live model inference provider |
| `REPOPILOT_PROFILE` | Model routing configuration profile |
| `GROQ_API_KEY` | API credential for Groq inference |

### Model configuration

The `groq_free` profile uses two inference tiers.

| Tier | Model | Purpose |
|---|---|---|
| Cheap | `openai/gpt-oss-20b` | Initial inference |
| Strong | `openai/gpt-oss-120b` | Escalation and complex repair attempts |

The router can escalate requests when responses fail configured
quality checks, structured output validation or other routing rules.

Model configuration is available in
[configs/routing.yaml](../configs/routing.yaml).

### API access

Obtain an API key from the [Groq Console](https://console.groq.com/).

Live inference depends on model availability, provider quotas
and rate limits.

Never commit API credentials to version control.

---

## 5. Docker Sandbox

RepoPilot executes repository tests inside an isolated Docker
environment.

The standard CLI and dashboard repair paths require Docker.

### Build the sandbox image

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .
```

### Verify the image

```powershell
docker image ls repopilot-runner
```

### Validate sandbox execution

```powershell
python scripts/test_docker_sandbox.py
```

A successful validation ends with:

```text
DOCKER SANDBOX VALIDATION PASSED
```

### Isolation controls

The sandbox implementation supports:

- Network-disabled test execution.
- Resource limits.
- Execution timeouts.
- Non-root container execution.
- Read-only root filesystem configuration.
- Temporary repair workspaces.

The target repository's tests must have access to their required
dependencies inside the runner image.

Projects requiring additional packages may need a customized
sandbox image.

Implementation:

- [Docker runner](../src/repopilot/sandbox/runner.py)
- [Resource limits](../src/repopilot/sandbox/limits.py)
- [Sandbox Dockerfile](../docker/Dockerfile.runner)

---

## 6. Demo Repository

RepoPilot includes a reproducible example for testing the complete
repair workflow.

### Generate the demo

```powershell
python scripts/create_demo_repo.py
```

This creates:

```text
demo_repo/
├── pricing.py
└── test_pricing.py
```

The demo intentionally contains an incorrect discount calculation.

### Defective implementation

```python
discount = price * discount_percent / 100

return price + discount
```

### Expected implementation

```python
discount = price * discount_percent / 100

return price - discount
```

### Expected behavior

| Price | Discount | Expected result |
|---:|---:|---:|
| 100 | 10% | 90 |
| 200 | 25% | 150 |
| 100 | 100% | 0 |

The demo also contains validation tests for invalid prices and
discount percentages.

To inspect the original failing tests:

```powershell
python -m pytest demo_repo -q
```

Failures in the discount calculation tests are expected before
repair.

Leave the defect unchanged when demonstrating RepoPilot's
automatic repair capabilities.

---

## 7. Frontend Installation

The dashboard is built using React, TypeScript, Vite and Tailwind CSS.

### Install frontend dependencies

```powershell
cd frontend

npm ci
```

### Validate the frontend

```powershell
npm run lint
```

### Create a production build

```powershell
npm run build
```

The compiled application is generated in:

```text
frontend/dist/
```

Return to the repository root:

```powershell
cd ..
```

---

## 8. Start RepoPilot

### Option A — Combined application

After building the frontend, start the FastAPI server.

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

FastAPI serves the compiled dashboard and API from the same server.

| Service | URL |
|---|---|
| Dashboard | http://127.0.0.1:8000 |
| API documentation | http://127.0.0.1:8000/docs |
| Health endpoint | http://127.0.0.1:8000/api/health |
| Benchmark results | http://127.0.0.1:8000/api/benchmarks |

### Option B — Development mode

Use separate terminals when developing the frontend and backend.

#### Terminal 1 — Backend

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000 --reload
```

#### Terminal 2 — Frontend

```powershell
cd frontend

npm run dev
```

Open:

http://127.0.0.1:5173

The Vite development server proxies API requests to the backend
running on port 8000.

### Stop the application

Press `Ctrl+C` in each running terminal.

---

## 9. Dashboard Usage

The dashboard provides a visual interface for creating repairs,
monitoring agent execution and reviewing generated patches.

### Step 1 — Select a repository

Select an available repository from the repository selector.

The default installation registers `demo_repo`.

Additional dashboard repositories must be explicitly registered in
[repositories.py](../src/repopilot/api/services/repositories.py).

### Step 2 — Describe the issue

Provide a clear description of the incorrect behavior.

Example:

> Customers are being charged more when a discount is applied.
> Correct the discount calculation while preserving existing input
> validation and test files.

A useful issue description includes:

- Current behavior.
- Expected behavior.
- Relevant file names or function names, when known.
- Reproduction steps or error messages.
- Constraints that the repair must preserve.

### Step 3 — Submit the repair

RepoPilot initializes the execution environment and begins
processing the issue.

```mermaid
flowchart TD
    A[Submit issue] --> B[Build repository index]
    B --> C[Plan repair]
    C --> D[Retrieve source evidence]
    D --> E[Analyze dependencies]
    E --> F[Generate candidate patch]
    F --> G[Execute tests]

    G -->|Failed and budget available| H[Reflect on failure]
    H --> F

    G -->|Passed or budget exhausted| I[Verify candidate]
    I --> J[Publish repair result]
```

### Step 4 — Monitor execution

The dashboard receives execution updates through Server-Sent Events.

Available monitoring information includes:

- Current agent.
- Agent execution status.
- Task progression.
- Token consumption.
- Model calls.
- Tool calls.
- Reflection loops.
- Test execution results.
- Execution duration.

### Step 5 — Review the result

A repair job can enter one of the following states.

| Status | Meaning |
|---|---|
| Queued | Waiting for execution |
| Running | Repair pipeline is active |
| Verified | Candidate passed the required checks |
| Rejected | Candidate did not satisfy verification requirements |
| Failed | Execution encountered an error |
| Cancelled | Job execution was cancelled |

Review the generated diff and verification report before integrating
a proposed repair.

### Repair history

Repair jobs and execution events are stored using SQLite.

Default database location:

```text
~/.repopilot/repopilot.db
```

The application creates the required database directory and
tables during initialization.

---

## 10. Command-Line Interface

The CLI provides direct access to the repair pipeline without
starting the dashboard.

### Available commands

```powershell
repopilot --help
```

```powershell
repopilot fix --help
```

### Generate a demo repair

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation. Preserve input validation and existing tests." --output ./artifacts/discount_fix.patch
```

### Repair another local repository

```powershell
repopilot fix --repo "C:\Projects\sample-project" --issue "Correct the calculation that produces an incorrect total when a discount is applied." --output "./artifacts/sample_fix.patch"
```

### CLI arguments

| Argument | Required | Description |
|---|---|---|
| `--repo` | Yes | Local target repository directory |
| `--issue` | Yes | Description of the defect |
| `--output` | No | Destination for the verified patch |

### Output requirements

When specifying an output file:

- Use a `.patch` or `.diff` extension.
- Select a destination outside the target repository.
- Use a filename that does not already exist.

The CLI creates missing parent directories automatically.

### Execution summary

The CLI reports:

- Retrieved evidence count.
- Impacted tests.
- Executed tests.
- Full-suite status.
- Network isolation.
- Reflection loops.
- LLM calls.
- Token consumption.
- Tool calls.
- Pipeline duration.
- Verification verdict.

### Exit codes

| Code | Meaning |
|---:|---|
| 0 | Repair verified successfully |
| 1 | Configuration, environment or execution error |
| 2 | Repair rejected or command-line argument error |
| 130 | Execution interrupted by the user |

### Review and apply a patch

RepoPilot leaves the original target repository unchanged during
standard repair execution.

To inspect the generated patch:

```powershell
Get-Content ./artifacts/discount_fix.patch
```

Check whether the patch applies cleanly:

```powershell
git -C ./demo_repo apply --check ../artifacts/discount_fix.patch
```

After reviewing the proposed changes, apply the patch:

```powershell
git -C ./demo_repo apply ../artifacts/discount_fix.patch
```

Run the demo tests again:

```powershell
python -m pytest demo_repo -q
```

For a real project, review changes on a separate Git branch and
run the project's own validation suite before merging.

---

## 11. Configuration

RepoPilot separates operational configuration from implementation
through YAML files.

| Configuration | Responsibility |
|---|---|
| [agents.yaml](../configs/agents.yaml) | Agent settings |
| [budget.yaml](../configs/budget.yaml) | Execution limits |
| [routing.yaml](../configs/routing.yaml) | Model selection and escalation |
| [retrieval.yaml](../configs/retrieval.yaml) | Retrieval and graph settings |
| [mcp_servers.yaml](../configs/mcp_servers.yaml) | MCP server configuration |

### Execution budgets

The supplied budget configuration specifies:

```yaml
budget:
  max_tokens: 100000
  max_cost_usd: 1.00
  max_tool_calls: 30
  max_loops: 3
```

| Parameter | Purpose |
|---|---|
| `max_tokens` | Token usage threshold |
| `max_cost_usd` | Estimated inference cost threshold |
| `max_tool_calls` | Tool usage threshold |
| `max_loops` | Reflection loop limit |

Budget checks occur at execution boundaries. An individual model
request can consume additional resources before the next check.

### Retrieval configuration

The supplied retrieval configuration includes:

| Parameter | Value |
|---|---:|
| Final retrieval count | 10 |
| Reciprocal rank fusion constant | 60 |
| BM25 weight | 0.45 |
| Vector weight | 0.40 |
| Graph traversal depth | 2 |

Graph expansion and reranking are performed separately from the
two-list reciprocal rank fusion calculation.

See [Agent Internals](agents.md) for implementation details
and configuration behavior.

---

## 12. Testing

### Complete automated test suite

```powershell
python -m pytest tests -q
```

The validated development snapshot contains 249 passing automated
tests.

### Unit tests

```powershell
python -m pytest tests/unit -q
```

### Integration tests

```powershell
python -m pytest tests/integration -q
```

### Docker sandbox validation

```powershell
python scripts/test_docker_sandbox.py
```

### Live model validation

```powershell
python scripts/test_live_llm.py
```

### Live repair validation

```powershell
python scripts/run_live_repair.py
```

Live validation scripts may consume provider quotas and require
configured API credentials.

### Frontend validation

```powershell
cd frontend

npm run lint

npm run build

npm audit --audit-level=high
```

---

## 13. Benchmark Evaluation

RepoPilot evaluates retrieval performance, controlled repair tasks
and real-world repository issues.

### Retrieval evaluation

Run from the repository root:

```powershell
python -m eval.run_eval --configs bm25_only vector_only hybrid_rerank navigator_full
```

### Synthetic repair evaluation

```powershell
python -m eval.repair_benchmark
```

### SWE-bench task inspection

```powershell
python -m eval.inspect_swebench --task sympy__sympy-14774
```

### Generate an individual prediction

```powershell
python -X utf8 -m eval.generate_prediction --task sympy__sympy-14774
```

Prediction generation requires:

- Task metadata under `eval/tasks/`.
- A local repository containing the specified base commit.
- Repository copies under `eval/.repos/`.
- Configured model provider credentials.

A generated prediction must be graded through the official
SWE-bench harness before it can be counted as resolved.

Official evaluation uses a separate environment containing the
SWE-bench package and Docker-compatible evaluation infrastructure.

### Recorded results

| Evaluation | Result |
|---|---:|
| Automated software tests | 249 passed |
| Synthetic repair | 5/5 |
| Synthetic regressions | 0/5 |
| Development subset | 3/8 |
| Held-out subset | 3/12 |
| Combined selected tasks | 6/20 |

The development and held-out groups serve different evaluation
purposes. The combined result covers 20 selected tasks from
SWE-bench Lite.

For methodology, limitations, historical results and official
evaluation reports, see the
[Evaluation Report](../eval/reports/benchmark_summary.md).

---

## 14. Troubleshooting

### Docker is unavailable

Start Docker Desktop and verify the engine:

```powershell
docker info
```

Check that Linux containers are enabled.

### Sandbox image is missing

Rebuild the runner image:

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .
```

### Groq API key is missing

Verify that:

- `.env` exists in the repository root.
- `GROQ_API_KEY` contains a valid credential.
- The configured provider is `groq`.
- The selected routing profile exists.

Restart the application after changing environment variables.

### Model rate limit exceeded

Wait for the provider quota to recover before retrying.

Avoid submitting multiple concurrent repair jobs when using a
limited inference profile.

### No evidence retrieved

Check whether:

- The target directory exists.
- The repository contains indexable Python files.
- Relevant source code is available locally.
- The issue description contains meaningful identifiers.

### No candidate patch generated

The Coder may return an empty edit list when the supplied evidence
does not justify a repair.

Inspect the retrieved files, selected source chunks, model response
and applicable validation errors.

### Patch rejected

Review:

- Failed test output.
- Patch applicability.
- Full-suite execution status.
- Network isolation.
- Verification reasoning.
- Remaining execution budget.

### Frontend unavailable

Verify that the frontend build exists:

```powershell
Test-Path frontend/dist/index.html
```

If required, rebuild it:

```powershell
cd frontend
npm ci
npm run build
cd ..
```

Restart the FastAPI server.

### Command not found

Activate the virtual environment and reinstall the editable package:

```powershell
.\.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev,eval]"
```

---

## 15. Security Considerations

RepoPilot processes repository source code and executes candidate
changes against repository tests.

Follow these practices:

- Use repositories you are authorized to analyze.
- Review source-sharing requirements before enabling live inference.
- Keep API credentials outside version control.
- Review generated patches before applying them.
- Keep Docker isolation enabled for standard repair execution.
- Inspect dependencies required by the target repository.
- Avoid exposing the local dashboard directly to the public internet.
- Treat generated patches and repository code as untrusted until reviewed.

Selected source evidence is transmitted to the configured model
provider during live inference.

Docker isolation reduces execution risks but does not guarantee
complete protection against arbitrary untrusted repositories.

Passing tests establishes correctness against the executed test
suite. Additional review may be necessary for behavior outside
the tested scenarios.

---

## Related Documentation

- [Project Overview](../README.md)
- [System Architecture](architecture.md)
- [Agent Internals and Algorithms](agents.md)
- [Repository Indexing](indexing.md)
- [Evaluation Report](../eval/reports/benchmark_summary.md)
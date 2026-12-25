# Contributing to RepoPilot

Thank you for your interest in contributing to RepoPilot.

RepoPilot is a collaborative AI engineering project exploring
automated software repair through multi-agent orchestration,
repository retrieval and isolated test execution.

Contributions that improve reliability, repair quality,
evaluation or documentation are welcome.

## Areas for contribution

- Source-code retrieval and ranking
- Repository indexing and dependency analysis
- Agent coordination and repair strategies
- Patch generation and validation
- Docker sandbox reliability
- Benchmark evaluation and reproducibility
- Frontend usability
- Documentation and testing

For significant architectural changes, open an issue first to discuss the proposed approach.

## 1. Development setup

Fork the repository and clone your fork.

```bash
git clone https://github.com/YOUR_USERNAME/RepoPilot.git

cd RepoPilot
```

Create a virtual environment.

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on Linux and macOS:

```bash
source .venv/bin/activate
```

Install development dependencies.

```bash
python -m pip install -e ".[dev,eval]"
```

For Docker configuration, model credentials and frontend setup, follow the [installation guide](docs/setup.md).

## 2. Create a branch

Create a separate branch for your contribution.

```bash
git switch -c fix/retrieval-ranking
```

Use descriptive branch names.

| Prefix | Purpose |
|---|---|
| `feature/` | New functionality |
| `fix/` | Bug fixes |
| `perf/` | Performance improvements |
| `docs/` | Documentation |
| `test/` | Test coverage |
| `refactor/` | Internal code improvements |

## 3. Development guidelines

### Python

- Follow the existing project structure.
- Use descriptive function and variable names.
- Add type annotations where appropriate.
- Keep agent responsibilities clearly separated.
- Preserve existing public interfaces whenever possible.
- Avoid unnecessary dependencies.

### Frontend

- Use TypeScript and reusable React components.
- Follow existing dashboard styling conventions.
- Preserve light and dark theme compatibility.
- Handle loading, empty and error states.

### AI and retrieval components

- Ground generated edits in repository evidence.
- Preserve source citations and line-number accuracy.
- Keep model prompts separate from implementation logic.
- Respect configured execution budgets.
- Document changes that affect model behavior or retrieval quality.

## 4. Testing

Run the backend test suite before submitting changes.

```bash
python -m pytest tests -q
```

For frontend changes, run:

```bash
cd frontend

npm ci

npm run lint

npm run build
```

Add regression tests for bug fixes whenever possible.

Changes to repair generation, retrieval or verification should include relevant evaluation results when available.

Live model calls and full SWE-bench evaluations are not required for every contribution. Clearly describe which checks were performed.

## 5. Benchmark integrity

Contributions affecting evaluation should preserve the integrity of the benchmark.

- Do not hardcode solutions for individual benchmark tasks.
- Do not use reference patches during candidate generation.
- Do not weaken or remove tests to improve reported results.
- Report unsuccessful attempts alongside successful repairs.
- Distinguish development tasks from held-out evaluation tasks.
- Document changes to datasets, model configurations and evaluation procedures.

See [Evaluation and Results](docs/evaluation.md) for the current methodology.

## 6. Security and repository hygiene

Do not commit:

- API keys or credentials
- Local `.env` files
- Virtual environments
- Local databases
- Downloaded benchmark repositories
- Private source code
- Generated dependency directories
- Unnecessary execution logs or caches

Changes involving repository access, patch application or sandbox execution should preserve existing isolation and validation mechanisms.

Avoid publishing sensitive security information in public issues.

## 7. Commit messages

Use concise, descriptive commit messages.

Examples:

```text
feat: add repository dependency visualization
fix: preserve indentation during patch generation
perf: improve retrieval candidate ranking
test: cover invalid patch ranges
docs: explain the verification workflow
refactor: simplify agent state updates
```

Keep unrelated changes in separate commits.

## 8. Submitting a pull request

Push your branch to your fork.

```bash
git push origin fix/retrieval-ranking
```

Open a pull request against the main branch.

Include:

- A summary of the problem
- An explanation of the proposed solution
- Relevant testing results
- Benchmark comparisons when applicable
- Screenshots for frontend changes
- Known limitations or remaining issues

Keep pull requests focused and easy to review.

## Reporting bugs

A useful bug report includes:

- Operating system and Python version
- Steps to reproduce the problem
- Expected behavior
- Actual behavior
- Relevant error messages
- A minimal reproducible example when possible

Remove credentials and confidential repository information before sharing logs.

## Project documentation

- [Project Overview](README.md)
- [Installation and Configuration](docs/setup.md)
- [Usage Guide](docs/usage.md)
- [System Architecture](docs/architecture.md)
- [Agent System](docs/agents.md)
- [Retrieval and Indexing](docs/retrieval.md)
- [Evaluation and Results](docs/evaluation.md)
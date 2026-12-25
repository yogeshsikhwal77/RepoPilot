# Installation and Configuration

This guide explains how to install RepoPilot, configure the LLM provider, prepare the Docker sandbox and launch the application locally.

## 1. Prerequisites

| Dependency | Purpose |
|---|---|
| Python 3.10+ | Backend and repair pipeline |
| Git | Repository management and patch operations |
| Docker | Isolated test execution |
| Node.js and npm | Frontend development and build |
| Groq API key | Live LLM inference |

The project has been developed and tested on Windows with Python 3.14, Node.js 24 and Docker Desktop.

WSL2 was used for the official SWE-bench evaluation environment.

The commands below use PowerShell.

## 2. Clone the repository

```powershell
git clone https://github.com/yogeshsikhwal77/RepoPilot.git

cd RepoPilot
```

## 3. Create a virtual environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

Upgrade pip and install the project with development and evaluation dependencies.

```powershell
python -m pip install --upgrade pip

python -m pip install -e ".[dev,eval]"
```

Editable installation allows local source changes to take effect without reinstalling the package.

Verify the installation:

```powershell
repopilot --help
```

## 4. Configure the LLM provider

Create a local environment file using the supplied template.

```powershell
Copy-Item .env.example .env
```

If an existing `.env` file contains your credentials, edit it directly instead of replacing it.

Open `.env` and configure the following variables:

```dotenv
LLM_PROVIDER=groq
REPOPILOT_PROFILE=groq_free
GROQ_API_KEY=your_actual_api_key
```

A Groq API key can be obtained from the [Groq Console](https://console.groq.com/keys).

### Environment variables

| Variable | Description |
|---|---|
| `LLM_PROVIDER` | Live inference provider |
| `REPOPILOT_PROFILE` | Model routing profile |
| `GROQ_API_KEY` | API credential for Groq |
| `REPOPILOT_WORKSPACE` | Optional directory containing local projects |

The current live provider implementation supports Groq.

Never commit API credentials or local environment files to version control.

### Model configuration

Model selection and routing behavior are configured through:

```text
configs/routing.yaml
```

Retrieval parameters are maintained separately in:

```text
configs/retrieval.yaml
```

The default configuration is suitable for running the initial demonstration.

## 5. Prepare the Docker sandbox

Start Docker Desktop and ensure the Docker engine is running.

```powershell
docker --version

docker info
```

Build the sandbox image from the repository root.

```powershell
docker build -t repopilot-runner:latest -f docker/Dockerfile.runner .
```

Verify that the image exists.

```powershell
docker image inspect repopilot-runner:latest
```

The repair runtime uses this image to execute candidate patches against repository tests.

Live CLI and dashboard repairs require Docker. Local execution fallback is disabled for these workflows.

### Sandbox considerations

- Tests run against a temporary repository copy.
- Network access is restricted during sandbox execution.
- The original repository remains unchanged.
- Required test dependencies must be available inside the sandbox.

Repositories with additional dependencies may require a customized runner image.

## 6. Prepare a demonstration repository

RepoPilot includes a script that creates a small Python project containing a reproducible pricing defect.

```powershell
python scripts/create_demo_repo.py
```

The generated repository contains:

```text
demo_repo/
├── pricing.py
└── test_pricing.py
```

The script preserves an existing demo repository.

This example can be used to validate the complete repair pipeline before working with larger projects.

## 7. Build the frontend

Install the frontend dependencies using the lockfile.

```powershell
cd frontend

npm ci
```

Create a production build.

```powershell
npm run build

cd ..
```

The generated frontend assets are stored in `frontend/dist`.

The FastAPI application serves these assets when the production build is available at startup.

## 8. Start the application

From the repository root, run:

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

Open the following addresses:

| Interface | URL |
|---|---|
| Dashboard | http://127.0.0.1:8000 |
| Repair history | http://127.0.0.1:8000/history |
| Benchmarks | http://127.0.0.1:8000/benchmarks |
| Settings | http://127.0.0.1:8000/settings |
| API documentation | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/api/health |

The backend initializes its local SQLite database automatically.

## 9. Frontend development mode

For frontend development, run the backend and Vite development server in separate terminals.

### Terminal 1 — Backend

```powershell
.\.venv\Scripts\Activate.ps1

python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

### Terminal 2 — Frontend

```powershell
cd frontend

npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The Vite development server forwards API requests to the backend.

## 10. Validate the installation

Run the backend test suite.

```powershell
python -m pytest tests -q
```

Check the frontend.

```powershell
cd frontend

npm run lint

npm run build

cd ..
```

These checks validate the implementation and frontend build. A live repair additionally requires a working Docker environment and valid model credentials.

## 11. Troubleshooting

| Problem | Suggested solution |
|---|---|
| `repopilot` command not found | Activate the virtual environment and reinstall the editable package |
| Missing API key | Check the `.env` file in the repository root |
| Docker unavailable | Start Docker Desktop and verify `docker info` |
| Runner image missing | Build `repopilot-runner:latest` |
| Frontend unavailable | Run `npm run build` and restart FastAPI |
| Backend disconnected | Verify that FastAPI is listening on port 8000 |
| Folder picker unavailable | Run the backend on a local desktop with Python Tk support |
| Model rate limit reached | Check the provider's available quota and configured routing profile |
| Missing test dependencies | Review the packages installed in the Docker runner |

## Privacy and security

RepoPilot sends issue descriptions and selected repository evidence to the configured LLM provider.

Review the target repository before submitting a repair. Avoid including credentials, confidential source code or sensitive data without appropriate authorization.

Keep the application bound to localhost when running it as a personal development tool.

## Next steps

- [Usage Guide](usage.md)
- [System Architecture](architecture.md)
- [Evaluation and Results](evaluation.md)
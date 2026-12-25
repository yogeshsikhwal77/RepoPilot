# Usage Guide

RepoPilot supports software repair through a command-line interface and an interactive web dashboard.

Both interfaces use the same underlying repair runtime.

Complete the [installation guide](setup.md) before running a live repair.

## 1. Running a repair from the CLI

The `fix` command accepts a repository path and an issue description.

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation while preserving existing validation."
```

To save the verified candidate patch:

```powershell
repopilot fix --repo ./demo_repo --issue "Fix the incorrect discount calculation while preserving existing validation." --output ./artifacts/discount_fix.patch
```

### Command arguments

| Argument | Required | Description |
|---|---|---|
| `--repo` | Yes | Path to the target repository |
| `--issue` | Yes | Natural-language description of the defect |
| `--output` | No | Destination for the verified `.patch` or `.diff` file |

The output path must be outside the target repository.

### Execution process

```mermaid
flowchart LR
    A[Issue] --> B[Index Repository]
    B --> C[Generate Patch]
    C --> D[Run Tests]
    D --> E[Verify]
    E --> F[Export Result]
```

The command reports execution information and exports the candidate patch when verification succeeds.

View the available command options using:

```powershell
repopilot fix --help
```

## 2. Running a repair from the dashboard

Start the backend and open the dashboard.

```powershell
python -m uvicorn repopilot.api.main:app --host 127.0.0.1 --port 8000
```

```text
http://127.0.0.1:8000
```

### Step 1 — Select a repository

Click **New repair**.

Choose a registered repository from the dropdown or use **Browse folder** to select a local Python project.

The native folder picker opens on the computer running the backend.

A typical project might contain:

```text
order_system/
├── orders/
│   ├── __init__.py
│   ├── checkout.py
│   └── shipping.py
└── tests/
    ├── __init__.py
    └── test_checkout.py
```

RepoPilot works best with projects containing executable tests and clearly defined expected behavior.

### Step 2 — Describe the issue

Provide enough information to reproduce the defect and understand the intended behavior.

A useful issue description contains:

- Current behavior
- Expected behavior
- Example inputs and outputs
- Constraints that must be preserved

Example:

> Customers are incorrectly charged a shipping fee when their order value is exactly ₹5,000. Orders worth ₹5,000 or more should qualify for free shipping after discounts have been applied. Preserve existing discount validation and shipping charges for smaller orders. Do not modify the tests.

### Step 3 — Start the repair

Click **Start repair**.

The backend creates a repair job and begins repository analysis.

The repair details page displays execution progress through the agent workflow.

### Step 4 — Monitor execution

The dashboard provides:

- Agent execution status
- Execution timeline
- Token consumption
- Tool usage
- Test results
- Reflection attempts
- Verification reasoning
- Generated patch

Execution events allow the user to follow the repair process while the job is running.

### Step 5 — Review the candidate

When verification succeeds, the repair details page provides a code review interface.

Available actions include:

- Compare original and proposed source code
- Inspect changed files
- Switch between split view and raw diff
- Copy the patch
- Download the patch

The proposed changes are presented for manual review.

## 3. Example repair walkthrough

The following example was executed through the web dashboard using a local multi-file Python project.

### Reported issue

Orders worth exactly ₹5,000 incorrectly incurred a shipping fee of ₹499.

### Existing implementation

```python
def shipping_fee(subtotal):
    if subtotal > 5000:
        return 0

    return 499
```

The checkout module calls this function after applying discounts.

```python
from .shipping import shipping_fee


def order_total(prices, discount=0):
    subtotal = sum(prices) - discount

    if subtotal < 0:
        raise ValueError(
            "Discount exceeds order value"
        )

    return subtotal + shipping_fee(subtotal)
```

### Generated repair

RepoPilot located the boundary-condition error in `orders/shipping.py`.

```diff
 def shipping_fee(subtotal):
-    if subtotal > 5000:
+    if subtotal >= 5000:
         return 0

     return 499
```

### Behavioral comparison

| Order value | Discount | Before repair | After repair |
|---:|---:|---:|---:|
| ₹4,999 | ₹0 | ₹5,498 | ₹5,498 |
| ₹5,000 | ₹0 | ₹5,499 | ₹5,000 |
| ₹5,001 | ₹0 | ₹5,001 | ₹5,001 |
| ₹6,000 | ₹1,000 | ₹5,499 | ₹5,000 |
| ₹6,000 | ₹1,001 | ₹5,498 | ₹5,498 |

### Execution results

| Metric | Result |
|---|---:|
| Evidence items retrieved | 6 |
| Candidate patches | 1 |
| Changed files | 1 |
| Lines added | 1 |
| Lines removed | 1 |
| Tests passed | 6/6 |
| Tokens consumed | 6,219 |
| Tool calls | 5 |
| Reflection loops | 0 |
| Execution time | 20.6 seconds |
| Docker isolation | Enabled |
| Final status | Verified |

The generated candidate corrected the boundary condition while preserving the existing validation logic.

This is a controlled demonstration. Model output and execution time may vary between runs.

## 4. Understanding repair outcomes

| Status | Meaning |
|---|---|
| Queued | The repair is waiting for execution |
| Running | The repair pipeline is active |
| Verified | The candidate passed the required checks and technical review |
| Rejected | The pipeline completed without an approved candidate |
| Failed | An execution error prevented successful completion |
| Cancelled | The repair was cancelled |

A rejected repair can contain valuable diagnostic information even when no verified patch is available.

Review the execution timeline, test report and verification reasoning to identify the cause.

## 5. Reviewing and applying a patch

Generating a candidate does not modify the original repository.

Before applying a downloaded patch, inspect the changes and confirm that the target repository is at the expected revision.

For a Git repository, open a terminal in the target project and check the working tree.

```powershell
git status
```

Create a separate branch for reviewing the repair.

```powershell
git switch -c review/repopilot-fix
```

Validate the patch against the current source.

```powershell
git apply --check C:\path\to\repair.patch
```

If validation succeeds, apply the patch.

```powershell
git apply C:\path\to\repair.patch
```

Inspect the resulting changes and run the project tests.

```powershell
git diff

python -m pytest -q
```

Commit the changes only after reviewing the implementation and confirming the expected behavior.

## 6. Dashboard overview

### Dashboard

The dashboard summarizes repair activity and resource consumption.

| Metric | Description |
|---|---|
| Total repairs | Number of submitted repair jobs |
| Success rate | Verified repairs divided by completed verified, rejected and failed jobs |
| Active jobs | Queued and running repairs |
| Tokens used | Recorded LLM token consumption |
| Average runtime | Mean recorded execution time for completed repairs |

Demo runs can be included or excluded using the dashboard filter.

Archived attempts remain part of the underlying performance statistics.

### Repair history

Repair history provides four views.

| View | Contents |
|---|---|
| Projects | Verified and active non-demo repairs |
| All attempts | Unarchived attempts, including unsuccessful repairs and demos |
| Archived | Previously archived repair jobs |
| SWE-bench | Saved benchmark tasks, outcomes and generated patches |

Archived jobs can be restored without losing their recorded execution information.

### Benchmarks

The Benchmarks page summarizes experimental results, including:

- Retrieval performance
- Synthetic repair success
- SWE-bench resolution rates
- Patch generation rates

Benchmark results are maintained separately from live dashboard statistics.

## 7. Local workspaces

Repositories placed inside the project's `workspaces` directory can be discovered by the backend.

```text
RepoPilot/
├── workspaces/
│   ├── calculator/
│   ├── order_system/
│   └── inventory_service/
└── src/
```

Create the workspace directory using:

```powershell
New-Item -ItemType Directory -Force workspaces
```

Alternatively, configure a custom workspace location.

```dotenv
REPOPILOT_WORKSPACE=C:/Projects
```

Restart the backend after changing the environment configuration.

Keep local project directories outside version control.

## 8. API overview

The FastAPI backend exposes endpoints for repository selection, repair submission, monitoring and evaluation.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Check backend availability |
| GET | `/api/repositories` | List registered repositories |
| POST | `/api/repositories/pick` | Open the local folder picker |
| POST | `/api/repairs` | Submit a repair |
| GET | `/api/repairs` | List repair jobs |
| GET | `/api/repairs/{job_id}` | Retrieve repair details |
| POST | `/api/repairs/{job_id}/archive` | Archive or restore a repair |
| GET | `/api/dashboard/stats` | Retrieve dashboard statistics |
| GET | `/api/benchmarks` | Retrieve benchmark summaries |

### Example repair request

```http
POST /api/repairs
Content-Type: application/json
```

```json
{
  "repo_name": "demo_repo",
  "issue": "Correct the discount calculation while preserving input validation."
}
```

A successful submission returns a job identifier that can be used to monitor execution.

Interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

## Related documentation

- [Installation and Configuration](setup.md)
- [System Architecture](architecture.md)
- [Agent System](agents.md)
- [Evaluation and Results](evaluation.md)
# Evaluation and Results

RepoPilot is evaluated across three areas:

1. Source-code retrieval
2. Automated repair of controlled Python defects
3. Real-world issue resolution using SWE-bench Lite

The evaluation separates retrieval quality, patch generation and successful issue resolution.

This distinction helps identify which stage of the repair pipeline limits overall performance.

## 1. Results overview

| Evaluation | Result |
|---|---:|
| Repository automated tests | 253 passed |
| Synthetic repair tasks | 5/5 resolved |
| Synthetic repair success rate | 100% |
| Best retrieval Recall@5 | 100% |
| SWE-bench V3 development | 3/8 resolved |
| SWE-bench V3 held-out | 3/12 resolved |
| Held-out patch generation rate | 25% |
| Held-out resolution rate | 25% |

The SWE-bench results represent selected subsets of the 300-instance SWE-bench Lite test split.

They should not be interpreted as a full benchmark score or a directly comparable leaderboard submission.

## 2. Evaluation environment

| Component | Configuration |
|---|---|
| Programming language | Python 3.14 |
| Development environment | Windows |
| SWE-bench environment | WSL2 |
| LLM provider | Groq |
| Model family | GPT-OSS 20B and 120B |
| Test execution | Docker |
| Benchmark dataset | SWE-bench Lite |
| Evaluation harness | SWE-bench 5.0.2 |
| Parallel evaluation workers | 1 |

The benchmark experiments used the available local hardware and model-provider resources.

Model availability, generated outputs and execution times may vary across runs.

## 3. Automated software testing

RepoPilot includes automated tests covering individual components and their integration.

The test suite validates areas including:

- Source parsing and indexing
- Symbol graph construction
- Retrieval and ranking
- Agent behavior
- Patch construction
- Reflection and verification
- Workflow orchestration
- API endpoints
- Workspace handling
- Repair history and dashboard filtering

### Recorded validation run

| Metric | Result |
|---|---:|
| Tests passed | 253 |
| Tests failed | 0 |
| Execution time | 79.29 seconds |
| Frontend production build | Passed |
| Frontend lint errors | 0 |
| Frontend lint warnings | 0 |

Run the backend test suite using:

```powershell
python -m pytest tests -q
```

Run frontend validation using:

```powershell
cd frontend

npm run lint

npm run build
```

These tests measure the correctness of RepoPilot's implementation. Autonomous repair performance is evaluated separately.

## 4. Retrieval evaluation

### Objective

Determine whether RepoPilot can identify source files relevant to a reported issue before attempting to generate a repair.

### Dataset

Nine selected SWE-bench Lite tasks were evaluated across four retrieval configurations.

Each configuration was executed once per task.

### Configurations

| Configuration | Description |
|---|---|
| BM25 only | Lexical source-code retrieval |
| Vector only | Vector similarity retrieval |
| Hybrid rerank | Combined retrieval with reranking |
| Full Navigator | Retrieval with dependency-aware navigation |

### Metrics

Recall@K measures the fraction of relevant files retrieved within the first K results.

$$
\operatorname{Recall@K} =
\frac{|R_K \cap G|}{|G|}
$$

Where:

- $R_K$ is the set of retrieved files within the first K results.
- $G$ is the set of relevant reference files.

### Results

| Retrieval configuration | Recall@5 | Recall@10 |
|---|---:|---:|
| BM25 only | **100.0%** | **100.0%** |
| Vector only | 66.7% | 88.9% |
| Hybrid rerank | 88.9% | 88.9% |
| Full Navigator | 77.8% | 77.8% |

### Observations

BM25 achieved the highest recall on this sample.

Exact identifiers, filenames and issue-specific terminology can provide strong lexical signals in software repositories.

The additional retrieval and navigation stages did not improve file recall on this particular task set.

Graph expansion can introduce related but less relevant candidates, while vector retrieval depends on the quality of the underlying representation.

The small sample size limits broader conclusions about retrieval performance.

Finding the correct file also does not guarantee that the final model context contains the exact lines required for a repair.

### Supporting material

- [Retrieval evaluation implementation](../eval/run_eval.py)
- [Retrieval metrics](../eval/retrieval_metrics.py)
- [Recorded retrieval results](../eval/reports/results.md)
- [Retrieval architecture](retrieval.md)

## 5. Synthetic repair benchmark

### Objective

Evaluate the complete repair pipeline under controlled conditions where the intended behavior is known.

Five small Python repositories were generated with reproducible defects.

Each repository included visible tests and additional hidden tests for independent evaluation.

### Results

| Task | Outcome | Tokens | CLI runtime |
|---|---|---:|---:|
| Percentage calculation | Resolved | 2,811 | 19.77s |
| Maximum selection | Resolved | 2,898 | 15.72s |
| Palindrome detection | Resolved | 2,678 | 15.90s |
| Average precision | Resolved | 2,915 | 17.09s |
| Free shipping boundary | Resolved | 2,744 | 16.46s |

### Aggregate performance

| Metric | Result |
|---|---:|
| Tasks attempted | 5 |
| Tasks resolved | 5 |
| Resolution rate | 100% |
| Observed regressions | 0 |
| Average CLI execution time | 16.99s |

The synthetic benchmark confirms that RepoPilot can complete the repair workflow on small, controlled defects.

These tasks contain limited repository complexity and are considerably simpler than real-world software maintenance problems.

### Supporting material

- [Synthetic benchmark implementation](../eval/repair_benchmark.py)
- [Synthetic benchmark results](../eval/reports/repair_results.json)

## 6. SWE-bench Lite evaluation

[SWE-bench](https://www.swebench.com/) evaluates software engineering systems using issues from real open-source repositories.

Each task includes a repository revision, an issue description and an evaluation environment for checking candidate patches.

RepoPilot was evaluated using selected instances from [SWE-bench Lite](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite).

### Evaluation workflow

```mermaid
flowchart TD
    A[SWE-bench Instance] --> B[Checkout Base Revision]
    B --> C[Repository Indexing]
    C --> D[Planning and Retrieval]
    D --> E[Context Expansion]
    E --> F[Generate Candidate Edits]
    F --> G{Valid Patch?}

    G -->|Yes| H[Export JSONL Prediction]
    G -->|No| I[Record No Patch]

    H --> J[Official SWE-bench Harness]
    J --> K[Docker Evaluation]
    K --> L[Resolved or Unresolved]
```

The prediction pipeline:

1. Checks out the task's base revision.
2. Builds repository indexes.
3. Generates a repair plan.
4. Retrieves and expands relevant evidence.
5. Generates structured source edits.
6. Constructs a candidate patch.
7. Checks patch applicability using `git apply --check`.
8. Exports valid predictions in JSONL format.

The official SWE-bench harness independently evaluates submitted patches inside Docker environments.

Reference patches are excluded from the repair generation process.

The benchmark prediction workflow does not execute the complete interactive CLI testing and reflection loop.

## 7. Evaluation metrics

### Patch generation rate

The proportion of attempted issues for which a candidate patch was submitted.

$$
\text{Patch Generation Rate} =
\frac{\text{Submitted Patches}}
{\text{Attempted Issues}}
\times 100
$$

### Resolution rate

The proportion of all attempted issues successfully resolved according to the evaluation harness.

$$
\text{Resolution Rate} =
\frac{\text{Resolved Issues}}
{\text{Attempted Issues}}
\times 100
$$

### Submitted patch success rate

The proportion of submitted patches that passed the official evaluation.

$$
\text{Submitted Patch Success Rate} =
\frac{\text{Resolved Issues}}
{\text{Submitted Patches}}
\times 100
$$

Resolution rate is the primary repair metric because it includes unsuccessful generation attempts.

## 8. Development benchmark

The development benchmark used the same eight issues across three iterations.

Failures from earlier runs informed changes to retrieval, context selection and patch generation.

### Performance across versions

| Version | Attempted | Submitted | Resolved | Resolution rate |
|---|---:|---:|---:|---:|
| V1 | 8 | 5 | 1 | 12.5% |
| V2 | 8 | 4 | 2 | 25.0% |
| V3 | 8 | 5 | 3 | **37.5%** |

V3 improved the development resolution rate by 25 percentage points compared with V1.

### Changes introduced during development

- Improved source evidence ranking
- Expanded relevant source context
- Improved explicit source retrieval
- Corrected source line-number handling
- Increased available Coder generation budget
- Refined structured edit instructions
- Improved control-flow and indentation guidance

Multiple changes were introduced across iterations. The observed improvement cannot be attributed to any single modification.

### V3 development results

| Instance | Patch generated | Outcome |
|---|---|---|
| `astropy__astropy-12907` | Yes | Unresolved |
| `django__django-11099` | No | No patch |
| `django__django-11179` | Yes | Resolved |
| `matplotlib__matplotlib-23913` | No | No patch |
| `psf__requests-2674` | Yes | Unresolved |
| `pytest-dev__pytest-5221` | No | No patch |
| `scikit-learn__scikit-learn-13439` | Yes | Resolved |
| `sympy__sympy-14774` | Yes | Resolved |

### V3 development summary

| Metric | Result |
|---|---:|
| Issues attempted | 8 |
| Patches submitted | 5 |
| Issues resolved | 3 |
| Submitted patches unresolved | 2 |
| No patch generated | 3 |
| Patch generation rate | 62.5% |
| Resolution rate | 37.5% |
| Submitted patch success rate | 60% |

Because the development issues informed implementation changes, a separate held-out evaluation was conducted.

## 9. Held-out evaluation

### Task selection

Twelve additional SWE-bench Lite issues were selected to evaluate the updated system on previously unused tasks.

The selection procedure:

1. Exclude the nine earlier evaluation tasks.
2. Restrict selection to eligible repositories available locally.
3. Sort eligible instances by identifier.
4. Sample twelve instances using Python random seed 42.
5. Preserve the selected identifiers for reproducibility.

The resulting sample contained nine Django issues and one issue each from Flask, Matplotlib and SymPy.

See the [held-out task list](../eval/unseen_v3.txt).

### Results

| Instance | Patch generated | Outcome |
|---|---|---|
| `django__django-13660` | Yes | Resolved |
| `django__django-11283` | No | No patch |
| `pallets__flask-5063` | No | No patch |
| `matplotlib__matplotlib-23964` | No | No patch |
| `django__django-16910` | No | No patch |
| `django__django-14580` | No | No patch |
| `django__django-13447` | Yes | Resolved |
| `django__django-13033` | No | No patch |
| `sympy__sympy-16281` | No | No patch |
| `django__django-11620` | No | No patch |
| `django__django-11583` | No | No patch |
| `django__django-13230` | Yes | Resolved |

### Aggregate performance

| Metric | Result |
|---|---:|
| Issues attempted | 12 |
| Patches submitted | 3 |
| Issues resolved | 3 |
| No patch generated | 9 |
| Patch generation rate | 25% |
| Resolution rate | **25%** |
| Submitted patch success rate | 100% |
| Reported infrastructure failures | 0 |

All three submitted patches passed the official evaluation harness.

However, nine tasks produced no submitted patch. The overall held-out resolution rate is therefore 25%.

The three successful repairs involved:

- Django shell command execution
- Django administrative application lists
- Django syndication framework comments

The sample is small and concentrated in Django, limiting conclusions about performance across other repositories.

## 10. Combined V3 results

The development and held-out groups contain twenty distinct issues.

| Metric | Development | Held-out | Combined |
|---|---:|---:|---:|
| Issues attempted | 8 | 12 | 20 |
| Patches submitted | 5 | 3 | 8 |
| Issues resolved | 3 | 3 | 6 |
| Submitted patches unresolved | 2 | 0 | 2 |
| No patch generated | 3 | 9 | 12 |
| Patch generation rate | 62.5% | 25% | 40% |
| Resolution rate | 37.5% | 25% | 30% |
| Submitted patch success rate | 60% | 100% | 75% |

The combined figure includes development examples used during system refinement.

The held-out result remains the more appropriate indicator of performance on previously unused tasks.

## 11. Failure analysis

The benchmark revealed several limitations in the current implementation.

### Incomplete source retrieval

An issue may require source files that are missing from the retrieved evidence.

For example, the Flask routes task retrieved request and testing helpers while missing the relevant CLI implementation.

Without the necessary source evidence, the Coder could not generate a justified repair.

### Context selection

Retrieving the correct file does not guarantee that its relevant implementation reaches the Coder.

During the Django auto-reloader task, the relevant source file was identified during retrieval but omitted from the final selected context.

This highlights the importance of evaluating context selection independently from file-level recall.

### Incorrect edit placement

A patch can be syntactically valid and applicable while failing to modify executable behavior.

In the Astropy development task, a generated edit inserted code into a docstring.

The patch passed applicability checks but did not correct the defect.

### Missing candidate patches

Twelve of the twenty combined V3 attempts produced no submitted patch.

This represents the largest observed category of unsuccessful outcomes.

Potential contributing factors include:

- Missing source evidence
- Incomplete implementation context
- Model uncertainty
- Complex multi-file dependencies
- Restrictive edit constraints

The recorded results do not establish the exact cause of every missing patch.

## 12. Feedback-assisted repair experiment

A separate experiment evaluated whether test feedback could improve an unsuccessful Flask repair.

| Instance | Attempt | Outcome |
|---|---|---|
| `pallets__flask-4045` | Initial prediction | Unresolved |
| `pallets__flask-4045` | Feedback-assisted retry | Resolved |

The second attempt used official test feedback and normalized patch line endings.

Because this experiment used additional evaluation information, it is excluded from the development and held-out benchmark totals.

The result illustrates the potential value of feedback-assisted repair, although it does not isolate the contribution of reflection from the line-ending correction.

## 13. Running the evaluations

### Retrieval evaluation

Run the retrieval comparison from the repository root.

```powershell
python -m eval.run_eval --configs bm25_only vector_only hybrid_rerank navigator_full
```

### Synthetic repair benchmark

```powershell
python -m eval.repair_benchmark
```

Live generation requires valid model credentials and a running Docker environment.

### SWE-bench evaluation

The SWE-bench experiments used a separate Linux environment under WSL2.

The prediction file must contain valid SWE-bench JSONL entries.

Example prediction structure:

```json
{
  "instance_id": "django__django-11179",
  "model_name_or_path": "RepoPilot",
  "model_patch": "..."
}
```

Run the official evaluation harness from an environment with SWE-bench installed.

```bash
python -m swebench.harness.run_evaluation \
  --dataset_name SWE-bench/SWE-bench_Lite \
  --predictions_path /path/to/predictions.jsonl \
  --max_workers 1 \
  --run_id repopilot-evaluation
```

Replace the prediction path with the appropriate local JSONL file.

The complete Lite dataset contains 300 instances. When evaluating a subset, the harness may report the remaining dataset instances as incomplete.

Only selected and attempted issues are included in the subset resolution calculations.

Regenerating predictions can produce different results because model responses are not guaranteed to be identical across runs.

## 14. Evaluation artifacts

| Artifact | Location |
|---|---|
| Retrieval evaluation | [results.md](../eval/reports/results.md) |
| Synthetic repair results | [repair_results.json](../eval/reports/repair_results.json) |
| Development task identifiers | [task_ids.txt](../eval/datasets/task_ids.txt) |
| Held-out task identifiers | [unseen_v3.txt](../eval/unseen_v3.txt) |
| V2 development report | [repopilot-v2.json](../eval/reports/swebench/repopilot-v2.json) |
| V3 development report | [repopilot-v3.json](../eval/reports/swebench/repopilot-v3.json) |
| V3 held-out report | [repopilot-unseen-v3.json](../eval/reports/swebench/repopilot-unseen-v3.json) |
| Benchmark summary | [benchmark_summary.md](../eval/reports/benchmark_summary.md) |

Saved V3 issue descriptions and generated patches are also available through the dashboard's SWE-bench history view.

## 15. Limitations and future work

The current evaluation has several limitations:

- The SWE-bench sample contains a limited number of issues.
- The held-out dataset is concentrated in one framework.
- Development tasks were reused during system refinement.
- Retrieval configurations were evaluated once per task.
- The standard vector backend uses feature hashing.
- Patch applicability does not establish behavioral correctness.
- The benchmark prediction workflow differs from the complete interactive repair pipeline.

Future improvements should prioritize:

1. Increasing relevant source coverage during retrieval.
2. Improving final context selection.
3. Reducing unnecessary no-patch outcomes.
4. Evaluating learned code embeddings.
5. Expanding evaluation across more repositories.
6. Measuring repair quality, latency and token consumption together.

The primary engineering objective is to improve the fraction of attempted issues resolved while preserving existing behavior and verification requirements.

## Related documentation

- [System Architecture](architecture.md)
- [Agent System](agents.md)
- [Retrieval and Indexing](retrieval.md)
- [Usage Guide](usage.md)
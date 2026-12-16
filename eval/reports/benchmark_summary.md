# RepoPilot — Evaluation Report

## 1. Overview

RepoPilot is an AI-powered repository repair system that combines
hybrid retrieval, AST-based code understanding, multi-agent
orchestration, sandboxed testing and iterative patch generation.

This report evaluates three capabilities:

- Source code retrieval
- Autonomous repair on synthetic programming tasks
- Real-world issue resolution using SWE-bench Lite

## 2. Evaluation Environment

| Component | Configuration |
|---|---|
| Development OS | Windows with WSL2 Ubuntu |
| Application Python | Python 3.14 |
| Sandbox | Docker |
| LLM Provider | Groq |
| Primary model | openai/gpt-oss-20b |
| Escalation model | openai/gpt-oss-120b |
| Orchestration | LangGraph |
| Retrieval | BM25, vector search and hybrid retrieval |
| External evaluation | Official SWE-bench harness |

## 3. Retrieval Evaluation

Nine selected SWE-bench Lite tasks were evaluated using four
retrieval configurations.

Each configuration was executed once per task.

| Configuration | Recall@5 | Recall@10 |
|---|---:|---:|
| BM25 | 100.0% | 100.0% |
| Vector only | 66.7% | 88.9% |
| Hybrid rerank | 88.9% | 88.9% |
| Full Navigator | 77.8% | 77.8% |

### Observations

BM25 achieved the highest retrieval recall on this subset.

Hybrid retrieval improved top-five recall over vector-only
retrieval.

Graph-based navigation introduced additional context but did
not consistently improve retrieval recall.

These results are limited to the selected tasks and should
not be generalized to the complete SWE-bench dataset.

## 4. Synthetic Autonomous Repair Benchmark

Five controlled Python repositories were generated with
reproducible defects.

Each repository contained visible tests and additional hidden
tests for independent verification.

| Task | Status | Tokens | CLI time |
|---|---|---:|---:|
| Percentage calculation | Resolved | 2811 | 19.77s |
| Maximum selection | Resolved | 2898 | 15.72s |
| Palindrome detection | Resolved | 2678 | 15.90s |
| Average precision | Resolved | 2915 | 17.09s |
| Free shipping boundary | Resolved | 2744 | 16.46s |

### Results

| Metric | Value |
|---|---:|
| Tasks evaluated | 5 |
| Tasks resolved | 5 |
| Resolution rate | 100% |
| Observed regressions | 0/5 |
| Recorded tokens | 14,046 |
| Average CLI execution time | 16.99s |

The reported run was conducted after correcting a Windows
output-encoding issue that affected an earlier run.

The synthetic benchmark measures controlled repair capability
and is separate from real-world issue resolution.

## 5. SWE-bench Lite Evaluation

### Methodology

Eight selected real-world issues were evaluated independently.

The prediction pipeline used:

1. Repository extraction at the specified base commit.
2. AST parsing and repository indexing.
3. Issue decomposition through the Planner.
4. Hybrid retrieval and dependency navigation.
5. Class-to-method context expansion.
6. Evidence-grounded candidate generation.
7. Git patch applicability validation.
8. External evaluation using the official SWE-bench harness.

Reference solution patches were excluded from candidate
generation.

Tasks producing no candidate were counted as unresolved.

### Independent Results

| Instance | Patch generated | Resolved |
|---|---|---|
| psf__requests-2674 | Yes | No |
| sympy__sympy-14774 | No | No |
| django__django-11099 | Yes | No |
| django__django-11179 | Yes | No |
| matplotlib__matplotlib-23913 | No | No |
| pytest-dev__pytest-5221 | No | No |
| astropy__astropy-12907 | Yes | No |
| scikit-learn__scikit-learn-13439 | Yes | Yes |

### Aggregate Metrics

| Metric | Result |
|---|---:|
| Independent tasks | 8 |
| Generated patches | 5 |
| Patch generation rate | 62.5% |
| Officially resolved tasks | 1 |
| Overall resolution rate | 12.5% |
| Resolution among generated patches | 20% |

RepoPilot independently resolved scikit-learn issue #13439
through an automatically generated implementation of pipeline
length support.

The result was verified using the official SWE-bench harness.

This evaluation covers a selected eight-task subset and does
not represent a full SWE-bench Lite score.

## 6. Feedback-Assisted Repair Experiment

### Flask — Issue #4045

The issue required validation of blueprint names containing dots.

The initial candidate located the relevant implementation but
generated an incorrect exception type.

The first evaluation produced:

| Metric | Result |
|---|---:|
| Failure tests passed | 0/2 |
| Regression tests passed | 50/50 |
| Resolution | Unresolved |

The Reflector received failure information from the official
evaluation and generated corrective feedback.

The subsequent candidate updated blueprint and endpoint
validation using explicit runtime exceptions.

After normalizing patch transport line endings, the official
evaluation resolved the issue.

| Metric | Result |
|---|---:|
| Retry generation time | 12.58s |
| Retry token usage | 7356 |
| Official evaluation time | 30.48s |
| Resolution | Resolved |

This experiment demonstrates feedback-assisted recovery.

Flask is treated as a development example because official
evaluation feedback informed the retry. It is excluded from
the independent resolution rate.

## 7. Failure Analysis

The evaluation identified several engineering limitations.

| Failure category | Observation |
|---|---|
| Context selection | Relevant implementation chunks omitted |
| Dependency ranking | Bundled dependencies prioritized |
| Test-heavy retrieval | Test code consumed generation context |
| Indentation errors | Generated edits altered control flow |
| String escaping | Incorrect regular expression escaping |
| Empty candidates | Model returned no justified edits |
| Token constraints | Oversized prompts or truncated responses |
| Platform compatibility | Windows and Linux line-ending differences |

## 8. Post-Benchmark Improvements

Following baseline evaluation, the system introduced:

- Python compilation checks before patch generation.
- Detection of potentially unsafe return-statement dedentation.
- Production-first context ranking.
- Reduced priority for bundled dependencies.
- Reflection-aware context selection.
- Additional patch-generation constraints.
- Regression tests for context ranking and patch correctness.

These changes passed the local regression suite.

Their impact on real-world resolution rates has not yet been
measured through an independent post-optimization benchmark.

## 9. Software Validation

| Metric | Result |
|---|---:|
| Automated tests passed | 206 |
| Automated tests failed | 0 |
| Full test suite runtime | 31.90s |

Test coverage includes:

- Repository parsing and indexing
- Symbol graph construction
- Retrieval and context selection
- MCP permissions
- LLM routing
- Budget enforcement
- Patch generation and application
- Cross-platform line endings
- Agent orchestration
- Reflection and verification
- Sandbox configuration
- End-to-end repair integration

## 10. Limitations

- Small independently evaluated task subset.
- Limited evidence of performance across repository types.
- Dependence on external model availability and rate limits.
- Incomplete cost measurement.
- Restricted context budgets.
- Limited support for complex multi-file changes.
- Additional security hardening required before accepting
  arbitrary untrusted repositories.
- Synthetic benchmark tasks have relatively low complexity.

## 11. Reproducibility

### Run automated tests

    python -m pytest tests -q

### Run synthetic repair benchmark

    python -m eval.repair_benchmark

### Validate SWE-bench task metadata

    python -m eval.validate_swebench

### Inspect an evaluation task

    python -m eval.inspect_swebench --task scikit-learn__scikit-learn-13439

### Generate a candidate prediction

    python -X utf8 -m eval.generate_prediction --task scikit-learn__scikit-learn-13439

Live generation requires configured provider credentials.
Official grading additionally requires the SWE-bench harness
and Docker-compatible evaluation environment.

## 12. Evaluation Artifacts

- results.md — Retrieval benchmark
- repair_results.json — Synthetic repair results
- swebench_validation.json — Dataset validation
- swebench/ — Official evaluation reports

## 13. Future Work

- Expand independent evaluation coverage.
- Improve source localization and context diversity.
- Introduce stronger semantic patch validation.
- Improve multi-file repair capabilities.
- Evaluate post-optimization performance.
- Build an interactive repair dashboard.
- Add persistent execution history and observability.
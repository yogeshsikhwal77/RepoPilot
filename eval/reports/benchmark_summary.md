# RepoPilot evaluation

**RepoPilot resolved 3 of 12 held-out SWE-bench Lite issues (25%).** It submitted three patches, and all three passed the official harness. The other nine runs returned no edits. The most useful measure here is the fraction of attempted issues resolved, since scoring only submitted patches would hide those nine failures.

| Run | Issues attempted | Patches submitted | Issues resolved | Resolution rate |
|---|---:|---:|---:|---:|
| V1 development | 8 | 5 | 1 | 12.5% |
| [V2 development](swebench/repopilot-v2.json) | 8 | 4 | 2 | 25% |
| [V3 development](swebench/repopilot-v3.json) | 8 | 5 | 3 | 37.5% |
| [V3 held-out](swebench/repopilot-unseen-v3.json) | 12 | 3 | 3 | 25% |

The three development runs reuse the same eight issues. V3 resolved 6 of 20 distinct issues across both groups (30%), including 6 of 8 submitted patches. This combined figure includes cases used during development. The evaluation covers a small subset of the 300-task Lite split.

## Held-out evaluation

We excluded the [nine earlier tasks](../datasets/task_ids.txt), sorted the remaining eligible test instances by ID, and sampled 12 with Python's random seed 42 from repositories available locally. The [saved task list](../unseen_v3.txt) fixes the exact selection. Nine tasks came from Django and one each from Flask, Matplotlib and SymPy. All three resolutions were in Django.

### Independent Results

| Instance | Patch generated | Resolved |
|---|---|---|
| django__django-13660 | Yes | Yes |
| django__django-11283 | No | No |
| pallets__flask-5063 | No | No |
| matplotlib__matplotlib-23964 | No | No |
| django__django-16910 | No | No |
| django__django-14580 | No | No |
| django__django-13447 | Yes | Yes |
| django__django-13033 | No | No |
| sympy__sympy-16281 | No | No |
| django__django-11620 | No | No |
| django__django-11583 | No | No |
| django__django-13230 | Yes | Yes |

### Aggregate Metrics

- Patch generation reached 3/12 (25%). The harness graded all three submissions without infrastructure errors.
- The resolved Django issues concerned shell execution, the admin app list and syndication comments.
- In the Flask routes task the Coder saw request and test helpers but lacked the CLI implementation. In Django #11583 retrieval found the auto-reloader file, but the final selection omitted it. These examples suggest two places to investigate, initial retrieval and final context selection.

## Development history

We used the failures below to refine context expansion, ranking, line numbering and the edit prompt. The changes were evaluated together, so the score differences do not isolate any individual change. “Failed” means the harness evaluated a patch and the issue remained unresolved.

| Instance | V1 | V2 | V3 |
|---|---|---|---|
| astropy__astropy-12907 | Failed | No patch | Failed |
| django__django-11099 | Failed | Failed | No patch |
| django__django-11179 | Failed | Resolved | Resolved |
| matplotlib__matplotlib-23913 | No patch | No patch | No patch |
| psf__requests-2674 | Failed | Failed | Failed |
| pytest-dev__pytest-5221 | No patch | No patch | No patch |
| scikit-learn__scikit-learn-13439 | Resolved | Resolved | Resolved |
| sympy__sympy-14774 | No patch | No patch | Resolved |

V1 reports cover [Requests](swebench/repopilot-requests-v1.json), [Django](swebench/repopilot-django-v1.json) and the [final batch](swebench/repopilot-final-batch-v1.json). The V3 Astropy patch illustrates why patch applicability alone is insufficient. It inserted code into a docstring and left executable behavior unchanged.

## How grading works

The [prediction script](../generate_prediction.py) checks out each task's base revision in a temporary workspace, indexes the source, plans the repair, retrieves evidence, expands context and drafts edits. It validates the patch with `git apply --check`. The official harness then runs the submitted patches in Docker. This path does not exercise the full CLI test and reflection loop.

The runs used Python 3.14, Groq GPT-OSS 20B and 120B, and SWE-bench 5.0.2 under WSL2. Generation excluded reference patches. Each issue without a submission counts as unresolved in its selected group. The harness lists other dataset instances as incomplete, so use the saved task IDs to calculate the denominator.

To grade a fresh batch in the activated WSL evaluation environment, set `PREDICTIONS` to the path of its JSONL file and use a unique run ID.

```bash
python -m swebench.harness.run_evaluation --dataset_name SWE-bench/SWE-bench_Lite --predictions_path "${PREDICTIONS:?Set PREDICTIONS first}" --max_workers 1 --run_id repopilot-recheck
```

Published reports record outcomes. Regrading the original predictions requires the local JSONL files. New model calls can produce different patches.

## Separate experiments

### Retrieval

Nine selected SWE-bench Lite tasks were evaluated using four
retrieval configurations.

Each configuration was executed once per task.

| Configuration | Recall@5 | Recall@10 |
|---|---:|---:|
| BM25 | 100.0% | 100.0% |
| Vector only | 66.7% | 88.9% |
| Hybrid rerank | 88.9% | 88.9% |
| Full Navigator | 77.8% | 77.8% |

The [retrieval report](results.md) measures file recall. BM25 led on this sample. A file match alone does not establish that the Coder saw the lines it needed.

### Synthetic repairs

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

The [synthetic run](repair_results.json) resolved five of five tasks with no observed regressions. Mean CLI time was 16.99 seconds.

### Feedback-assisted Flask repair

[Flask #4045 initially failed](swebench/repopilot-flask-v1.json). A [retry](swebench/repopilot-flask-v2-lf.json) used official test feedback and normalized patch line endings. It passed and is excluded from both repair groups.

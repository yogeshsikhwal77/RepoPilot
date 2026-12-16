import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, TypeAdapter


router = APIRouter(tags=["Benchmarks"])

REPORTS_DIR = (
    Path(__file__).resolve().parents[4]
    / "eval"
    / "reports"
)


class SyntheticResult(BaseModel):
    task: str
    resolved: bool
    regressed: bool | None = None
    tokens: int | None = Field(default=None, ge=0)
    seconds: float | None = Field(default=None, ge=0)
    status: str


def read_json(filename: str):
    return json.loads(
        (REPORTS_DIR / filename).read_text(encoding="utf-8")
    )


def read_table(content: str, header: str):
    lines = content.splitlines()

    start = next(
        i for i, line in enumerate(lines)
        if line.strip() == header
    )

    expected = len(header.strip("|").split("|"))
    rows = []

    for line in lines[start + 2:]:
        if not line.strip().startswith("|"):
            break

        cells = [
            cell.strip()
            for cell in line.strip().strip("|").split("|")
        ]

        if len(cells) != expected:
            raise ValueError("Invalid benchmark table")

        rows.append(cells)

    if not rows:
        raise ValueError("Empty benchmark table")

    return rows


def recall(value: str) -> float:
    number = float(value.split("±")[0].strip())

    if not 0 <= number <= 1:
        raise ValueError("Invalid retrieval recall")

    return number * 100


def yes_no(value: str) -> bool:
    if value not in {"Yes", "No"}:
        raise ValueError("Invalid benchmark status")

    return value == "Yes"


def load_retrieval():
    content = (REPORTS_DIR / "results.md").read_text(
        encoding="utf-8"
    )

    rows = read_table(
        content,
        "| config | tasks | runs | recall@5 | recall@10 | "
        "resolve rate | regression rate | "
        "cost / resolved ($) | errors |",
    )

    return [
        {
            "config": row[0],
            "tasks": int(row[1]),
            "runs": int(row[2]),
            "recall_at_5": recall(row[3]),
            "recall_at_10": recall(row[4]),
        }
        for row in rows
    ]


def load_independent():
    content = (
        REPORTS_DIR / "benchmark_summary.md"
    ).read_text(encoding="utf-8")

    section = content.split(
        "### Independent Results", 1
    )[1].split("### Aggregate Metrics", 1)[0]

    return [
        {
            "instance": row[0],
            "generated": yes_no(row[1]),
            "resolved": yes_no(row[2]),
        }
        for row in read_table(
            section,
            "| Instance | Patch generated | Resolved |",
        )
    ]


def load_feedback():
    task = "pallets__flask-4045"
    results = []

    for label, filename in [
        ("Initial attempt", "repopilot-flask-v1.json"),
        ("Feedback-assisted retry", "repopilot-flask-v2-lf.json"),
    ]:
        report = read_json(f"swebench/{filename}")

        if task not in report["completed_ids"]:
            raise ValueError("Incomplete feedback evaluation")

        results.append({
            "attempt": label,
            "instance": task,
            "resolved": task in report["resolved_ids"],
        })

    return results


@router.get("/benchmarks")
def benchmarks():
    try:
        synthetic = TypeAdapter(
            list[SyntheticResult]
        ).validate_python(
            read_json("repair_results.json")
        )

        if not synthetic:
            raise ValueError("Empty synthetic benchmark")

        return {
            "retrieval": load_retrieval(),
            "synthetic": synthetic,
            "independent": load_independent(),
            "feedback": load_feedback(),
        }

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        StopIteration,
    ):
        raise HTTPException(
            status_code=503,
            detail="Benchmark reports are missing or invalid.",
        ) from None
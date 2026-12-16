"""AST-based expansion of retrieved class evidence."""

from __future__ import annotations

import ast
import re

from pathlib import Path

from repopilot.orchestrator.state import (
    AgentState,
    Evidence,
)


def expand_methods(
    root: Path,
    state: AgentState,
) -> AgentState:
    """Expand relevant classes into method-level evidence."""

    words = set(
        re.findall(
            r"[a-z]+",
            state.task_input.lower(),
        )
    )

    seen = {
        ev.chunk_id
        for ev in state.collected_evidence
    }

    extra = []

    for ev in state.collected_evidence:
        c = ev.citation

        if not c.path.endswith(".py"):
            continue

        if "tests" in c.path.split("/"):
            continue

        if not re.search(
            r"(?m)^\s*class\s+\w+",
            ev.content,
        ):
            continue

        path = (root / c.path).resolve()

        if not path.is_relative_to(root.resolve()):
            continue

        try:
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)

        except (OSError, SyntaxError, UnicodeError):
            continue

        lines = text.splitlines()

        for cls in ast.walk(tree):
            if not isinstance(cls, ast.ClassDef):
                continue

            if not c.start_line <= cls.lineno <= c.end_line:
                continue

            if cls.name.lower() not in words:
                continue

            for fn in cls.body:
                if not isinstance(
                    fn,
                    (ast.FunctionDef, ast.AsyncFunctionDef),
                ):
                    continue

                start = fn.lineno
                end = fn.end_lineno

                if end is None:
                    continue

                key = f"{c.path}:{start}-{end}"

                if key in seen:
                    continue

                seen.add(key)

                extra.append(
                    Evidence(
                        chunk_id=key,
                        source_type="code",
                        retrieval="graph",
                        citation=c.model_copy(
                            update={
                                "start_line": start,
                                "end_line": end,
                            }
                        ),
                        content="\n".join(
                            lines[start - 1:end]
                        ),
                    )
                )

    return state.model_copy(
        update={
            "collected_evidence": (
                extra + state.collected_evidence
            )
        }
    )
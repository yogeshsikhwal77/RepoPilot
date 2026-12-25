"""AST-based expansion of retrieved class evidence."""

from __future__ import annotations

import ast
import re

from pathlib import Path

from repopilot.orchestrator.state import (
    AgentState,
    Evidence,
)


def _exception_context(root, state, seen):
    """Find exception handling in nearby source files for qualified errors."""
    modules = set(re.findall(
        r"\b((?:[A-Za-z_]\w*\.)+[A-Za-z_]\w*)\.[A-Z]\w*(?:Error|Exception)\b",
        state.task_input,
    ))
    if not modules:
        return

    root = root.resolve()
    scanned = set()
    remaining = 4
    for ev in state.collected_evidence:
        c = ev.citation
        if ev.source_type != "code" or not c.path.endswith(".py"):
            continue
        folder = (root / c.path).parent.resolve()
        if not folder.is_relative_to(root):
            continue
        if {"tests", "test", "vendor", "_vendor", "packages"} & set(
            folder.relative_to(root).parts
        ):
            continue
        if folder in scanned or len(scanned) >= 3:
            continue
        scanned.add(folder)
        for path in sorted(folder.glob("*.py"))[:60]:
            if path.is_symlink() or path.name.startswith("test_") or path.name.endswith("_test.py"):
                continue
            try:
                if not path.is_file() or path.stat().st_size > 500_000:
                    continue
                text = path.read_text(encoding="utf-8")
                if "except " not in text:
                    continue
                tree = ast.parse(text)
            except (OSError, SyntaxError, UnicodeError, RecursionError):
                continue

            names = {
                alias.asname or alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module
                and any(m == node.module or m.endswith("." + node.module) for m in modules)
                for alias in node.names
            }
            if not names:
                continue
            lines = text.splitlines()
            relative = path.relative_to(root).as_posix()
            for block in ast.walk(tree):
                if not isinstance(block, ast.Try) or not any(
                    isinstance(n, ast.Name) and n.id in names
                    for handler in block.handlers if handler.type
                    for n in ast.walk(handler.type)
                ):
                    continue
                start, end = block.lineno, block.end_lineno
                if end is None or end - start > 90:
                    continue
                key = f"{relative}:{start}-{end}"
                if key in seen:
                    continue
                seen.add(key)
                yield Evidence(
                    chunk_id=key, source_type="code", retrieval="graph",
                    citation=c.model_copy(update={
                        "path": relative, "start_line": start, "end_line": end,
                    }),
                    content="\n".join(lines[start - 1:end]),
                )
                remaining -= 1
                if not remaining:
                    return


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

    extra = list(_exception_context(root, state, seen))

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

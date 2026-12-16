"""Evidence-grounded code edits and deterministic unified diffs."""

from __future__ import annotations

import difflib
import json

from pathlib import Path, PurePosixPath
from textwrap import dedent

from pydantic import BaseModel, Field

from repopilot.agents.base import (
    AgentConfig,
    BaseAgent,
    Usage,
    load_agent_config,
)
from repopilot.agents.planner import parse_json
from repopilot.llm.router import LLMRouter
from repopilot.orchestrator.state import (
    AgentState,
    Evidence,
    Patch,
)


class LineEdit(BaseModel):

    chunk_id: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    replacement_lines: list[str]


class CoderAgent(BaseAgent):

    name = "coder"

    writes = frozenset({"draft_patches"})

    def __init__(
        self,
        router: LLMRouter,
        repo_path: str | Path,
        config: AgentConfig | None = None,
    ):

        super().__init__(
            config or load_agent_config(self.name)
        )

        self.router = router
        self.root = Path(repo_path).resolve()

        self.prompt = (
            Path(__file__).resolve().parents[1]
            / "llm/prompts/coder.md"
        ).read_text(encoding="utf-8")

    def _collect_sources(self, state: AgentState):

        evidence: dict[str, Evidence] = {}
        files: dict[str, str] = {}
        context = []

        for ev in state.collected_evidence:

            path = ev.citation.path
            relative = PurePosixPath(path)

            if (
                ev.source_type not in {"code", "test", "doc"}
                or not path
                or relative.is_absolute()
                or ".." in relative.parts
                or relative.as_posix() != path
                or any(
                    c in path
                    for c in ("\\", ":", "\n", "\r", "\t", "\0")
                )
            ):
                continue

            try:
                target = (self.root / path).resolve()

                target.relative_to(self.root)

                if path not in files:
                    files[path] = target.read_text(
                        encoding="utf-8"
                    )

            except (OSError, ValueError):
                continue

            lines = files[path].splitlines()

            start = ev.citation.start_line
            end = ev.citation.end_line

            if not 1 <= start <= end <= len(lines):
                continue

            source = "\n".join(
                lines[start - 1:end]
            )

            if ev.content.rstrip("\n") not in {
                source,
                dedent(source),
            }:
                continue

            if ev.chunk_id in evidence:
                continue

            evidence[ev.chunk_id] = ev

            context.append({
                "chunk_id": ev.chunk_id,
                "path": path,
                "commit": ev.citation.commit,
                "start_line": start,
                "end_line": end,
                "lines": lines[start - 1:end],
            })

        return evidence, files, context

    @staticmethod
    def _build_patches(
        content: str,
        evidence,
        files,
    ) -> list[Patch]:

        data = parse_json(content)

        if (
            not isinstance(data, dict)
            or not isinstance(data.get("edits"), list)
        ):
            raise ValueError(
                "Expected a JSON object containing edits."
            )

        edits = [
            LineEdit.model_validate(item)
            for item in data["edits"]
        ]

        grouped = {}

        for edit in edits:

            if edit.chunk_id not in evidence:
                raise ValueError(
                    "Edit references unknown evidence."
                )

            citation = evidence[edit.chunk_id].citation

            if not (
                citation.start_line
                <= edit.start_line
                <= edit.end_line
                <= citation.end_line
            ):
                raise ValueError(
                    "Edit is outside cited source lines."
                )

            if any(
                "\n" in line
                or "\r" in line
                or "\0" in line
                for line in edit.replacement_lines
            ):
                raise ValueError(
                    "Each replacement entry must be one line."
                )

            grouped.setdefault(
                citation.path,
                [],
            ).append(
                (edit, citation.commit)
            )

        patches = []

        commits = {
            commit
            for group in grouped.values()
            for _, commit in group
        }

        if len(commits) > 1:
            raise ValueError(
                "Edits use mixed base commits."
            )

        for path, group in grouped.items():

            original = files[path]
            updated = original.splitlines()

            ordered = sorted(
                group,
                key=lambda item: item[0].start_line,
            )

            last_end = 0

            for edit, _ in ordered:

                if edit.start_line <= last_end:
                    raise ValueError(
                        "Overlapping edits."
                    )

                last_end = edit.end_line

            for edit, _ in reversed(ordered):

                updated[
                    edit.start_line - 1:edit.end_line
                ] = edit.replacement_lines

            changed = "\n".join(updated)

            if original.endswith("\n") and updated:
                changed += "\n"

            diff = "".join(
                line
                if line.endswith("\n")
                else line + "\n\\ No newline at end of file\n"
                for line in difflib.unified_diff(
                    original.splitlines(keepends=True),
                    changed.splitlines(keepends=True),
                    fromfile=f"a/{path}",
                    tofile=f"b/{path}",
                )
            )

            if diff:
                patches.append(
                    Patch(
                        filepath=path,
                        diff=diff,
                        base_commit=ordered[0][1],
                    )
                )

        return patches

    def _run(
        self,
        state: AgentState,
        usage: Usage,
    ) -> dict:

        evidence, files, context = self._collect_sources(state)

        if not context:
            return {"draft_patches": []}

        def valid_edits(text: str) -> bool:

            try:
                self._build_patches(
                    text,
                    evidence,
                    files,
                )
                return True

            except (ValueError, TypeError, IndexError):
                return False

        self.step()

        response = self.router.complete(
            json.dumps({
                "issue": state.task_input,
                "tasks": [
                    node.model_dump()
                    for node in state.task_graph
                ],
                "reflection": state.reflection_notes,
                "evidence": context,
            }),
            task_type=self.name,
            system_prompt=self.prompt,
            require_json=True,
            validator=valid_edits,
            loop_index=state.loop_count,
            temperature=self.config.temperature,
        )

        usage.add(
            Usage(
                tokens=(
                    response.prompt_tokens
                    + response.completion_tokens
                ),
                cost_usd=response.cost_usd,
                tool_calls=response.attempts,
            )
        )

        return {
            "draft_patches": self._build_patches(
                response.content,
                evidence,
                files,
            )
        }
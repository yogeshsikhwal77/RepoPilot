"""Evidence-grounded code edits and deterministic unified diffs."""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path, PurePosixPath
from textwrap import dedent
import ast
from collections import Counter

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

                files[path] = target.read_bytes().decode("utf-8")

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

        # Prioritize explicit source locations mentioned in issues.
        issue = state.task_input
        
        for path, source_text in files.items():
        
            if path not in issue:
                continue
        
            source_lines = source_text.splitlines()
        
            references = re.finditer(
                rf"\bline\s+(\d+)\s+(?:of|in)\s+`?{re.escape(path)}(?![\w./])"
                rf"|{re.escape(path)}:(\d+)\b",
                issue,
                re.IGNORECASE,
            )
        
            for match in references:
                line = int(match.group(1) or match.group(2))
        
                if not 1 <= line <= len(source_lines):
                    continue
        
                start = max(1, line - 12)
                end = min(len(source_lines), line + 12)
        
                chunk_id = f"{path}:{start}-{end}"
        
                if chunk_id in evidence:
                    continue
        
                original = next(
                    (
                        ev for ev in evidence.values()
                        if ev.citation.path == path
                    ),
                    None,
                )
        
                if original is None:
                    continue
        
                content = "\n".join(source_lines[start - 1:end])
        
                evidence[chunk_id] = Evidence(
                    chunk_id=chunk_id,
                    source_type="code",
                    retrieval="graph",
                    citation=original.citation.model_copy(
                        update={
                            "start_line": start,
                            "end_line": end,
                        }
                    ),
                    content=content,
                )
        
                context.append({
                    "chunk_id": chunk_id,
                    "path": path,
                    "commit": original.citation.commit,
                    "start_line": start,
                    "end_line": end,
                    "lines": source_lines[start - 1:end],
                    "explicit_reference": True,
                })

        return evidence, files, context

    @staticmethod
    def _unreachable_statements(source: str) -> Counter:
        """Find statements following unconditional control transfers."""

        tree = ast.parse(source)

        unreachable = Counter()

        terminators = (
            ast.Return,
            ast.Raise,
            ast.Break,
            ast.Continue,
        )

        for node in ast.walk(tree):
            for field in ("body", "orelse", "finalbody"):
                statements = getattr(node, field, None)

                if not isinstance(statements, list):
                    continue

                terminated = False

                for statement in statements:
                    if not isinstance(statement, ast.stmt):
                        continue

                    if terminated:
                        signature = ast.dump(
                            statement,
                            include_attributes=False,
                        )
                        unreachable[signature] += 1

                    if isinstance(statement, terminators):
                        terminated = True

        return unreachable


    @staticmethod
    def _validate_python_patch(
        path: str,
        original: str,
        changed: str,
        ordered: list,
    ) -> None:
        """Validate generated Python and detect unsafe dedentation."""

        if not path.endswith(".py"):
            return

        try:
            compile(
                changed,
                path,
                "exec",
                dont_inherit=True,
            )

        except SyntaxError as exc:
            raise ValueError(
                f"Invalid Python patch in {path}:"
                f"{exc.lineno}: {exc.msg}"
            ) from exc

        try:
            previous_unreachable = (
                CoderAgent._unreachable_statements(original)
            )
        except SyntaxError:
            previous_unreachable = Counter()

        new_unreachable = (
            CoderAgent._unreachable_statements(changed)
        )

        introduced = new_unreachable - previous_unreachable

        if introduced:
            raise ValueError(
                f"Generated patch introduces unreachable "
                f"code in {path}"
            )

        original_lines = original.splitlines()

        for edit, _ in ordered:
            if edit.start_line != edit.end_line:
                continue

            if not edit.replacement_lines:
                continue

            old_line = original_lines[edit.start_line - 1]
            new_line = edit.replacement_lines[0]

            if not new_line.strip():
                continue

            old_expanded = old_line.expandtabs(8)
            new_expanded = new_line.expandtabs(8)

            old_indent = (
                len(old_expanded)
                - len(old_expanded.lstrip())
            )

            new_indent = (
                len(new_expanded)
                - len(new_expanded.lstrip())
            )

            if (
                old_line.lstrip().startswith("return ")
                and new_indent < old_indent
            ):
                raise ValueError(
                    f"Replacement unexpectedly dedents "
                    f"a return statement in {path}:"
                    f"{edit.start_line}"
                )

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


            eol = "\r\n" if "\r\n" in original else "\n"
            changed = eol.join(updated)

            if original.endswith("\n") and updated:
                changed += eol

            CoderAgent._validate_python_patch(
                path,
                original,
                changed,
                ordered,
            )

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

    @staticmethod
    def _select_context(
        context: list[dict],
        issue: str,
        max_chars: int = 11000,
        max_chunks: int = 10,
    ) -> list[dict]:
        """Select relevant evidence within a limited prompt budget."""

        stopwords = {
            "the", "and", "for", "this", "that",
            "with", "from", "should", "when", "are",
            "was", "has", "have", "into", "only",
            "not", "fix", "file", "code", "using",
            "tests", "source", "changes", "issue",
        }

        def keywords(text):
            return {
                word.rstrip("s")
                for word in re.findall(
                    r"[a-zA-Z]{3,}",
                    text.lower(),
                )
                if word not in stopwords
            }

        issue_words = keywords(issue)

        def score(item):
            path = item["path"].lower()
            content = "\n".join(item["lines"])

            path_words = keywords(path)
            content_words = keywords(content)

            relevance = 0

            
            if item.get("explicit_reference", False):
                relevance += 100

            relevance += 8 * len(
                issue_words & path_words
            )

            relevance += 2 * len(
                issue_words & content_words
            )

            first_line = (
                item["lines"][0].strip()
                if item["lines"]
                else ""
            )

            # Prefer executable function-level evidence.
            if first_line.startswith(("def ", "async def ")):
                relevance += 10

            # Constructors commonly contain initialization
            # and input validation logic.
            if first_line.startswith("def __init__("):
                relevance += 12

            # Prefer definitions related to the issue.
            relevance += 5 * len(
                issue_words & keywords(first_line)
            )

            # Prefer existing validation patterns.
            if any(
                pattern in content
                for pattern in (
                    "raise ValueError",
                    "raise TypeError",
                    "raise AssertionError",
                    "assert ",
                )
            ):
                relevance += 4

            if path.startswith("src/"):
                relevance += 5

            if (
                path.startswith("tests/")
                or "/tests/" in path
                or path.split("/")[-1].startswith("test_")
            ):
                relevance -= 12

            if path.endswith(".py"):
                relevance += 2

            # Reduce priority of documentation-heavy class headers.
            if first_line.startswith("class "):
                relevance -= 5

            return relevance

        def priority(item):
            path = PurePosixPath(item["path"].lower())
            parts = set(path.parts)
        
            is_test = (
                bool({"test", "tests", "testing"} & parts)
                or path.name.startswith("test_")
                or path.name.endswith("_test.py")
                or path.name == "conftest.py"
            )
        
            is_vendor = bool(
                {"vendor", "_vendor", "vendored", "packages"}
                & parts
            )
        
            is_example = bool(
                {
                    "examples",
                    "example",
                    "tutorials",
                    "docs",
                    "doc",
                    "benchmarks",
                } & parts
            )
        
            if is_test:
                return 0
        
            if is_example:
                return 1
        
            if is_vendor:
                return 2
        
            if item.get("explicit_reference", False):
                return 4
        
            return 3


        ranked = sorted(
            context,
            key=lambda item: (
                priority(item),
                score(item),
            ),
            reverse=True,
        )

        selected = []
        used_chars = 0
        seen = set()
        test_count = 0
        max_test_chunks = 2

        for item in ranked:
            if len(selected) >= max_chunks:
                break

            is_test_chunk = priority(item) == 0
            if is_test_chunk and test_count >= max_test_chunks:
                continue

            key = (
                item["path"],
                item["start_line"],
                item["end_line"],
            )

            if key in seen:
                continue

            compact = {
                "chunk_id": item["chunk_id"],
                "path": item["path"],
                "start_line": item["start_line"],
                "end_line": item["end_line"],
                "lines": item["lines"],
            }

            size = len(
                json.dumps(
                    compact,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )

            if used_chars + size > max_chars:
                continue

            selected.append(compact)
            if is_test_chunk:
                test_count += 1
            used_chars += size
            seen.add(key)

        return selected

    def _run(
        self,
        state: AgentState,
        usage: Usage,
    ) -> dict:

        evidence, files, context = self._collect_sources(state)

        if not context:
            return {"draft_patches": []}

        original_count = len(context)
        print("\n[Coder] Available evidence:")

        for item in context:
            print(
                f"{item['path']} | "
                f"{item['start_line']}-{item['end_line']} | "
                f"{len(chr(10).join(item['lines']))} chars"
            )

        selection_query = state.task_input

        if state.reflection_notes:
            selection_query += (
                "\n" + state.reflection_notes[-1][:600]
            )

        context = self._select_context(
            context=context,
            issue=selection_query,
            max_chars=11000,
            max_chunks=10,
        )

        if not context:
            raise ValueError(
                "No evidence fits the Coder context budget."
            )

        selected_ids = {
            item["chunk_id"]
            for item in context
        }

        evidence = {
            key: value
            for key, value in evidence.items()
            if key in selected_ids
        }

        def valid_edits(text: str) -> bool:
            try:
                patches  = self._build_patches(
                    text,
                    evidence,
                    files,
                )
                return bool(patches)

            except (ValueError, TypeError, IndexError):
                return False

        payload = {
            "issue": state.task_input,
            "tasks": [
                node.description
                for node in state.task_graph
                if node.assigned_agent == "coder"
            ],
            "reflection": [
                note[:500]
                for note in state.reflection_notes[-2:]
            ],
            "evidence": [
                {
                    **item,
                    "lines": [
                        f"{number}: {line}"
                        for number, line in enumerate(
                            item["lines"],
                            start=item["start_line"],
                        )
                    ],
                }
                for item in context
            ],
        }

        prompt = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        print(
            f"[Coder] Evidence selected: "
            f"{len(context)}/{original_count}"
        )

        print(
            f"[Coder] Prompt characters: "
            f"{len(prompt)}"
        )

        print("[Coder] Selected evidence:")

        for item in context:
            print(
                f"\n  File: {item['path']}"
                f"\n  Chunk: {item['chunk_id']}"
                f"\n  Lines: {item['start_line']}"
                f"-{item['end_line']}"
            )

            preview = "\n".join(item["lines"][:6])

            print("  Preview:")
            print(preview)
            print("-" * 50)

        self.step()

        response = self.router.complete(
            prompt,
            task_type=self.name,
            system_prompt=self.prompt,
            require_json=True,
            validator=valid_edits,
            loop_index=state.loop_count,
            temperature=self.config.temperature,
            max_tokens=6144,
        )
        print("\n[Coder] Model:", response.model_used)
        print("[Coder] Tier:", response.tier_used)
        print("[Coder] Escalated:", response.escalated)
        print("[Coder] Prompt tokens:", response.prompt_tokens)
        print("[Coder] Completion tokens:", response.completion_tokens)

        print("\n[Coder] Raw response:")
        print(response.content)
        print("-" * 60)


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

        try:
            patches = self._build_patches(
                response.content,
                evidence,
                files,
            )

        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Coder returned incomplete or invalid JSON. "
                f"Model: {response.model_used}, "
                f"completion tokens: {response.completion_tokens}. "
                f"Check the output token budget."
            ) from exc

        return {
            "draft_patches": patches,
        }

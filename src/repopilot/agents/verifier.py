"""Deterministic patch checks followed by an LLM relevance review."""

from __future__ import annotations

import ast
import difflib
import json
import subprocess
import tempfile

from pathlib import Path, PurePosixPath
from textwrap import dedent

from pydantic import BaseModel, Field, StrictBool

from repopilot.agents.base import (
    AgentConfig,
    BaseAgent,
    Usage,
    load_agent_config,
)
from repopilot.agents.planner import parse_json
from repopilot.llm.router import LLMRouter
from repopilot.orchestrator.state import AgentState, Verdict


class Review(BaseModel):

    approved: StrictBool
    reasoning: str = Field(min_length=1)


class VerifierAgent(BaseAgent):

    name = "verifier"

    writes = frozenset({"verification_verdict"})

    def __init__(
        self,
        router: LLMRouter,
        repo_path: str | Path,
        config: AgentConfig | None = None,
        require_isolation: bool = False,
    ):

        super().__init__(
            config or load_agent_config(self.name)
        )

        self.router = router
        self.root = Path(repo_path).resolve()
        self.require_isolation = require_isolation

        self.prompt = (
            Path(__file__).resolve().parents[1]
            / "llm/prompts/verifier.md"
        ).read_text(encoding="utf-8")

    @staticmethod
    def valid_review(content: str) -> bool:

        try:
            Review.model_validate(parse_json(content))
            return True

        except (ValueError, TypeError, IndexError):
            return False

    def check_candidate(self, state: AgentState) -> None:

        report = state.current_test_report

        if (
            report is None
            or not report.passed
            or not report.ran_full_suite
            or report.total_run <= 0
            or report.failed_tests
        ):
            raise ValueError(
                "A non-empty passing full-suite report is required."
            )

        if self.require_isolation and not report.network_isolated:
            raise ValueError(
                "Tests did not run in a network-isolated sandbox."
            )

        if not set(state.impact_set) <= set(report.impacted_tests):
            raise ValueError(
                "Impacted tests are missing from the report."
            )

        if not state.draft_patches:
            raise ValueError("No candidate patches.")

        paths = [
            patch.filepath
            for patch in state.draft_patches
        ]

        if len(paths) != len(set(paths)):
            raise ValueError("Duplicate patch path.")

        if len({
            patch.base_commit
            for patch in state.draft_patches
        }) != 1:
            raise ValueError("Mixed patch base commits.")

        with tempfile.TemporaryDirectory(
            prefix="repopilot_verify_"
        ) as tmp:

            root = Path(tmp)

            for patch in state.draft_patches:

                path = patch.filepath
                relative = PurePosixPath(path)

                if (
                    not path
                    or relative.is_absolute()
                    or ".." in relative.parts
                    or relative.as_posix() != path
                    or any(
                        c in path
                        for c in ("\\", ":", "\n", "\r", "\t", "\0")
                    )
                ):
                    raise ValueError("Unsafe patch path.")

                source = (self.root / path).resolve()

                source.relative_to(self.root)

                original = source.read_text(
                    encoding="utf-8"
                )

                before = original.splitlines()
                covered = set()

                for ev in state.collected_evidence:

                    citation = ev.citation

                    if (
                        citation.path != path
                        or citation.commit != patch.base_commit
                    ):
                        continue

                    if ev.source_type not in {
                        "code", "test", "doc"
                    }:
                        continue

                    if not (
                        1
                        <= citation.start_line
                        <= citation.end_line
                        <= len(before)
                    ):
                        continue

                    text = "\n".join(
                        before[
                            citation.start_line - 1:
                            citation.end_line
                        ]
                    )

                    if ev.content.rstrip("\n") in {
                        text,
                        dedent(text),
                    }:
                        covered.update(
                            range(
                                citation.start_line,
                                citation.end_line + 1,
                            )
                        )

                if not covered:
                    raise ValueError(
                        f"No matching source evidence: {path}"
                    )

                diff = patch.diff.encode("utf-8")

                stats = subprocess.run(
                    [
                        "git",
                        "-c",
                        "core.autocrlf=false",
                        "apply",
                        "--numstat",
                        "-z",
                        "-",
                    ],
                    cwd=root,
                    input=diff,
                    capture_output=True,
                    check=True,
                ).stdout.split(b"\0")

                fields = stats[0].split(b"\t", 2)

                if (
                    len(stats) != 2
                    or stats[1] != b""
                    or len(fields) != 3
                    or not fields[0].isdigit()
                    or not fields[1].isdigit()
                    or fields[2].decode("utf-8") != path
                ):
                    raise ValueError(
                        "Patch must address exactly its declared file."
                    )

                target = root / path

                target.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                target.write_bytes(source.read_bytes())

                subprocess.run(
                    [
                        "git",
                        "-c",
                        "core.autocrlf=false",
                        "apply",
                        "-",
                    ],
                    cwd=root,
                    input=diff,
                    capture_output=True,
                    check=True,
                )

                changed = target.read_text(
                    encoding="utf-8"
                )

                after = changed.splitlines()

                if before == after:
                    raise ValueError(
                        "Patch has no source change."
                    )

                matcher = difflib.SequenceMatcher(
                    None,
                    before,
                    after,
                    autojunk=False,
                )

                for tag, i1, i2, _, _ in matcher.get_opcodes():

                    if tag == "equal":
                        continue

                    if i1 == i2:

                        if not ({i1, i1 + 1} & covered):
                            raise ValueError(
                                "Insertion outside cited source."
                            )

                    elif not set(
                        range(i1 + 1, i2 + 1)
                    ) <= covered:

                        raise ValueError(
                            "Change outside cited source."
                        )

                if target.suffix == ".py":
                    ast.parse(
                        changed,
                        filename=path,
                    )

    def _run(
        self,
        state: AgentState,
        usage: Usage,
    ) -> dict:

        try:
            self.check_candidate(state)

        except (
            ValueError,
            OSError,
            SyntaxError,
            subprocess.CalledProcessError,
        ) as exc:

            return {
                "verification_verdict": Verdict(
                    approved=False,
                    reasoning=str(exc),
                    executable_checks_passed=False,
                )
            }

        self.step()

        response = self.router.complete(
            json.dumps({
                "issue": state.task_input,
                "evidence": [
                    ev.model_dump()
                    for ev in state.collected_evidence
                ],
                "patches": [
                    patch.model_dump()
                    for patch in state.draft_patches
                ],
                "test_report": (
                    state.current_test_report.model_dump()
                ),
            }),
            task_type=self.name,
            system_prompt=self.prompt,
            require_json=True,
            validator=self.valid_review,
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

        try:
            review = Review.model_validate(
                parse_json(response.content)
            )

        except (ValueError, TypeError, IndexError):

            review = Review(
                approved=False,
                reasoning="Invalid verifier response.",
            )

        return {
            "verification_verdict": Verdict(
                approved=review.approved,
                reasoning=review.reasoning,
                executable_checks_passed=True,
            )
        }
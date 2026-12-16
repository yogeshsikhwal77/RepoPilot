"""Turn failed test reports into actionable repair feedback."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from repopilot.agents.base import (
    AgentConfig,
    BaseAgent,
    Usage,
    load_agent_config,
)
from repopilot.agents.planner import parse_json
from repopilot.llm.router import LLMRouter
from repopilot.orchestrator.state import AgentState


class Reflection(BaseModel):

    failure_type: str = Field(min_length=1)
    root_cause: str = Field(min_length=1)
    next_action: str = Field(min_length=1)


class ReflectorAgent(BaseAgent):

    name = "reflector"

    writes = frozenset({"reflection_notes"})

    def __init__(
        self,
        router: LLMRouter,
        config: AgentConfig | None = None,
    ):

        super().__init__(
            config or load_agent_config(self.name)
        )

        self.router = router

        self.prompt = (
            Path(__file__).resolve().parents[1]
            / "llm/prompts/reflector.md"
        ).read_text(encoding="utf-8")

    @staticmethod
    def valid_feedback(content: str) -> bool:

        try:
            Reflection.model_validate(
                parse_json(content)
            )
            return True

        except (ValueError, TypeError, IndexError):
            return False

    def _run(
        self,
        state: AgentState,
        usage: Usage,
    ) -> dict:

        report = state.current_test_report

        if report is None or report.passed:
            return {
                "reflection_notes": list(
                    state.reflection_notes
                )
            }

        self.step()

        payload = {
            "issue": state.task_input,
            "test_report": {
                **report.model_dump(),
                "error_logs": report.error_logs[-3000:],
            },
            "patches": [
                patch.model_dump()
                for patch in state.draft_patches
            ],
            "evidence": [
                {
                    "path": ev.citation.path,
                    "start_line": ev.citation.start_line,
                    "end_line": ev.citation.end_line,
                    "content": ev.content[:600],
                }
                for ev in state.collected_evidence[:5]
            ],
            "previous_feedback": state.reflection_notes,
        }

        response = self.router.complete(
            json.dumps(payload),
            task_type=self.name,
            system_prompt=self.prompt,
            require_json=True,
            validator=self.valid_feedback,
            max_tokens=1024,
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

            feedback = Reflection.model_validate(
                parse_json(response.content)
            )

            note = (
                f"{feedback.failure_type}: "
                f"{feedback.root_cause}\n"
                f"Next action: {feedback.next_action}"
            )

        except (ValueError, TypeError, IndexError):

            note = (
                f"Inspect failed tests {report.failed_tests}: "
                f"{report.error_logs[-1000:]}"
            )

        return {
            "reflection_notes": [
                *state.reflection_notes,
                note,
            ]
        }
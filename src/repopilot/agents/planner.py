"""LLM planner with typed DAG validation."""

from __future__ import annotations

import json
from pathlib import Path

from repopilot.agents.base import (
    AgentConfig,
    BaseAgent,
    Usage,
    load_agent_config,
)
from repopilot.llm.router import LLMRouter
from repopilot.orchestrator.scheduler import TaskScheduler
from repopilot.orchestrator.state import AgentState, TaskNode


def parse_json(text: str):

    text = text.strip()

    if text.startswith("```") and text.endswith("```"):
        text = (
            text.split("\n", 1)[1]
            .rsplit("```", 1)[0]
            .strip()
        )

    return json.loads(text)


class PlannerAgent(BaseAgent):

    name = "planner"

    writes = frozenset({"task_graph"})

    roles = {
        "retriever",
        "navigator",
        "coder",
        "tester",
        "verifier",
    }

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
            / "llm/prompts/planner.md"
        ).read_text(encoding="utf-8")

    @classmethod
    def parse_plan(cls, content: str) -> list[TaskNode]:

        data = parse_json(content)

        if (
            not isinstance(data, dict)
            or not isinstance(data.get("tasks"), list)
        ):
            raise ValueError(
                "Expected a JSON object containing tasks."
            )

        nodes = [
            TaskNode.model_validate(item)
            for item in data["tasks"]
        ]

        ids = {
            node.node_id
            for node in nodes
        }

        if not nodes or len(ids) != len(nodes):
            raise ValueError(
                "Task IDs must be unique and the plan non-empty."
            )

        for node in nodes:

            role = (
                node.assigned_agent or ""
            ).strip().lower()

            if not node.node_id.strip() or not node.description.strip():
                raise ValueError(
                    "Task ID and description are required."
                )

            if role not in cls.roles:
                raise ValueError(
                    f"Unknown agent: {role}"
                )

            if not set(node.dependencies) <= ids:
                raise ValueError(
                    "Unknown task dependency."
                )

            if len(set(node.dependencies)) != len(node.dependencies):
                raise ValueError(
                    "Duplicate dependency."
                )

            node.assigned_agent = role
            node.status = "pending"

        required = {
            "retriever",
            "navigator",
            "coder",
            "tester",
        }

        if not required <= {
            node.assigned_agent
            for node in nodes
        }:
            raise ValueError(
                "Plan is missing a required stage."
            )

        TaskScheduler.topological_batches(nodes)

        return nodes

    @classmethod
    def valid_plan(cls, content: str) -> bool:

        try:
            cls.parse_plan(content)
            return True

        except (ValueError, TypeError, IndexError):
            return False

    def _run(
        self,
        state: AgentState,
        usage: Usage,
    ) -> dict:

        self.step()

        response = self.router.complete(
            json.dumps({"issue": state.task_input}),
            task_type=self.name,
            system_prompt=self.prompt,
            require_json=True,
            validator=self.valid_plan,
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
            "task_graph": self.parse_plan(response.content)
        }
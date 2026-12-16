"""Live LLM provider configuration for RepoPilot."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from repopilot.llm.client import OpenAIClient
from repopilot.llm.router import LLMRouter, RouterConfig


ROOT = Path(__file__).resolve().parents[3]


def build_live_router(
    profile: str | None = None,
    config_path: str | Path | None = None,
) -> LLMRouter:
    """Build a configured live LLM router."""

    load_dotenv(ROOT / ".env")

    provider = os.getenv(
        "LLM_PROVIDER",
        "groq",
    ).strip().lower()

    selected_profile = profile or os.getenv(
        "REPOPILOT_PROFILE",
        "groq_free",
    )

    if provider != "groq":
        raise ValueError(
            f"Unsupported live provider: {provider}"
        )

    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key or api_key == "your_actual_api_key":
        raise ValueError(
            "GROQ_API_KEY is missing. Configure your .env file."
        )

    routing_path = (
        Path(config_path)
        if config_path
        else ROOT / "configs" / "routing.yaml"
    )

    if not routing_path.is_file():
        raise FileNotFoundError(
            f"Routing configuration missing: {routing_path}"
        )

    config = RouterConfig.from_yaml(
        routing_path,
        profile=selected_profile,
    )

    if not {"cheap", "strong"} <= config.models.keys():
        raise ValueError(
            "Both cheap and strong tiers are required."
        )

    expected_url = "https://api.groq.com/openai/v1"

    for tier, spec in config.models.items():
        if spec.provider != "groq":
            raise ValueError(
                f"Unexpected provider for tier {tier}."
            )

        if (spec.base_url or "").rstrip("/") != expected_url:
            raise ValueError(
                f"Unexpected endpoint for tier {tier}."
            )

    client = OpenAIClient(
        api_key=api_key,
        base_url=expected_url,
        timeout=60.0,
        max_retries=1,
    )

    return LLMRouter(
        llm_client=client,
        config=config,
        enabled=True,
        offline_fallback=False,
    )
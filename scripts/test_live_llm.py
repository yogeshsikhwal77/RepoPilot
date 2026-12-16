"""Manual smoke test for RepoPilot's live LLM provider."""

import json
import time

from repopilot.llm.provider import build_live_router


def main():
    print("=" * 55)
    print("RepoPilot — Live LLM Test")
    print("=" * 55)

    router = build_live_router()

    print("Provider: Groq")
    print("Cheap model:", router.config.models["cheap"].name)
    print("Strong model:", router.config.models["strong"].name)

    prompt = """
You are a software engineering assistant.

Analyze this Python function:

def add(a, b):
    return a - b

Return only a valid JSON object with these keys:

{
    "bug": "description of the bug",
    "fix": "correct Python return statement",
    "confidence": 0.95
}

Do not include Markdown formatting.
"""

    start = time.perf_counter()

    response = router.complete(
        prompt=prompt,
        system_prompt=(
            "You are an expert Python debugging assistant. "
            "Respond with valid JSON only."
        ),
        task_type="default",
        require_json=True,
        max_tokens=1024,
    )

    elapsed = time.perf_counter() - start

    print("\nModel used:", response.model_used)
    print("Tier:", response.tier_used)
    print("Escalated:", response.escalated)
    print("Prompt tokens:", response.prompt_tokens)
    print("Completion tokens:", response.completion_tokens)
    print("Latency:", round(elapsed, 2), "seconds")

    print("\nRaw response:")
    print(response.content)

    data = json.loads(response.content)

    required = {"bug", "fix", "confidence"}

    if not required.issubset(data):
        raise ValueError("Missing required response fields.")

    if "a+b" not in data["fix"].replace(" ", ""):
        raise ValueError("Model suggested an incorrect fix.")

    print("\nJSON validation: PASSED")
    print("Bug correction: PASSED")
    print("Live LLM integration: PASSED")


if __name__ == "__main__":
    main()
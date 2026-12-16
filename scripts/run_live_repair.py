"""End-to-end live RepoPilot repair demonstration."""

import difflib
import time

from pathlib import Path
from tempfile import TemporaryDirectory

from repopilot.agents.tester import TesterAgent
from repopilot.llm.provider import build_live_router
from repopilot.orchestrator.state import AgentState
from repopilot.runtime import build_orchestrator


SOURCE = "def add(a, b):\n    return a - b\n"

FIXED = SOURCE.replace("a - b", "a + b")

EXPECTED = "".join(
    difflib.unified_diff(
        SOURCE.splitlines(True),
        FIXED.splitlines(True),
        fromfile="a/calc.py",
        tofile="b/calc.py",
    )
)


class FixtureTester(TesterAgent):
    """Allow only the expected arithmetic repair during local testing."""

    def evaluate_patches(self, patches, impacted_tests=()):
        if (
            len(patches) != 1
            or patches[0].filepath != "calc.py"
            or patches[0].diff != EXPECTED
        ):
            raise ValueError(
                "Unexpected patch blocked before execution."
            )

        return super().evaluate_patches(
            patches,
            impacted_tests,
        )


def main():
    print("=" * 60)
    print("RepoPilot — Live Autonomous Repair")
    print("=" * 60)

    router = build_live_router()

    with TemporaryDirectory() as folder:
        root = Path(folder)

        source = root / "calc.py"

        source.write_text(
            SOURCE,
            encoding="utf-8",
        )

        (root / "test_calc.py").write_text(
            "from calc import add\n\n"
            "def test_add():\n"
            "    assert add(2, 3) == 5\n"
            "    assert add(-4, 1) == -3\n",
            encoding="utf-8",
        )

        print("\n[1] Temporary repository created")

        print("\nOriginal code:")
        print(SOURCE)

        print("[2] Building repository index")

        app = build_orchestrator(
            root,
            router,
            trusted_local=False,
        )

        print("[3] Agents initialized")

        issue = (
            "Fix add in calc.py. Replace only the incorrect "
            "operator on the return line so add computes "
            "the sum. Keep tests unchanged."
        )

        print("\nIssue:", issue)

        print("\n[4] Running live repair pipeline...")

        start = time.perf_counter()

        result = app.invoke(
            AgentState(task_input=issue)
        )

        elapsed = time.perf_counter() - start

        answer = result.final_answer
        report = answer.test_report
        verdict = answer.verification_verdict

        print("\n" + "=" * 60)
        print("TASK GRAPH")
        print("=" * 60)

        for node in result.task_graph:
            print(
                f"{node.assigned_agent:<15}"
                f"{node.status:<15}"
                f"{node.description}"
            )

        print("\n" + "=" * 60)
        print("RETRIEVAL")
        print("=" * 60)

        print("Evidence:", len(result.collected_evidence))
        print("Impacted tests:", result.impact_set)

        print("\n" + "=" * 60)
        print("LLM CALLS")
        print("=" * 60)

        for index, response in enumerate(
            router.call_history, 1
        ):
            print(
                f"{index}. {response.model_used} | "
                f"Tier: {response.tier_used} | "
                f"Tokens: "
                f"{response.prompt_tokens + response.completion_tokens}"
            )

        print("\n" + "=" * 60)
        print("TEST RESULTS")
        print("=" * 60)

        print("Passed:", report.passed)
        print("Tests executed:", report.total_run)
        print("Full suite:", report.ran_full_suite)
        print("Network isolated:", report.network_isolated)
        print("Reflection loops:", result.loop_count)

        if report.error_logs:
            print("Errors:", report.error_logs)

        print("\n" + "=" * 60)
        print("VERIFICATION")
        print("=" * 60)

        if verdict:
            print("Approved:", verdict.approved)
            print(
                "Executable checks:",
                verdict.executable_checks_passed,
            )
            print("Reasoning:", verdict.reasoning)

        print("\n" + "=" * 60)
        print("USAGE")
        print("=" * 60)

        print("Total tokens:", result.tokens_used)
        print("Tool calls:", result.tool_calls)
        print("LLM calls recorded:", len(router.call_history))
        print("Execution time:", round(elapsed, 2), "seconds")

        if source.read_text(encoding="utf-8") != SOURCE:
            raise RuntimeError(
                "Original repository was modified."
            )

        if not (
            verdict
            and verdict.approved
            and verdict.executable_checks_passed
            and report.passed
            and report.ran_full_suite
            and report.total_run > 0
            and len(answer.diffs) == 1
            and answer.diffs[0].diff == EXPECTED
            and report.network_isolated
        ):
            raise RuntimeError(
                report.error_logs
                or "Repair was not verified."
            )

        print("\n" + "=" * 60)
        print("GENERATED PATCH")
        print("=" * 60)

        for patch in answer.diffs:
            print(patch.diff)

        print("=" * 60)
        print("AUTONOMOUS REPAIR: SUCCESS")
        print("Original repository unchanged.")
        print("=" * 60)


if __name__ == "__main__":
    main()
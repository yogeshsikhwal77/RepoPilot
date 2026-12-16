import pytest

from types import SimpleNamespace

from repopilot.agents.coder import CoderAgent


def make_edit(line, replacement):
    return [
        (
            SimpleNamespace(
                start_line=line,
                end_line=line,
                replacement_lines=replacement,
            ),
            "abc123",
        )
    ]


def test_valid_python_patch():
    original = "def add(a, b):\n    return a - b\n"

    changed = "def add(a, b):\n    return a + b\n"

    CoderAgent._validate_python_patch(
        "calc.py",
        original,
        changed,
        make_edit(2, ["    return a + b"]),
    )


def test_invalid_python_patch():
    original = "def add(a, b):\n    return a - b\n"

    changed = "def add(a, b):\n    return a +\n"

    with pytest.raises(ValueError, match="Invalid Python"):
        CoderAgent._validate_python_patch(
            "calc.py",
            original,
            changed,
            make_edit(2, ["    return a +"]),
        )


def test_rejects_dedented_return():
    original = (
        "def calculate(x):\n"
        "    if x:\n"
        "        result = 10\n"
        "        return result\n"
    )

    changed = (
        "def calculate(x):\n"
        "    if x:\n"
        "        result = 10\n"
        "    return result\n"
    )

    with pytest.raises(ValueError, match="dedents"):
        CoderAgent._validate_python_patch(
            "calc.py",
            original,
            changed,
            make_edit(4, ["    return result"]),
        )


def test_non_python_file_skips_compilation():
    CoderAgent._validate_python_patch(
        "README.md",
        "Old content",
        "# Documentation",
        [],
    )


def make_context(path):
    return {
        "chunk_id": f"{path}:1-2",
        "path": path,
        "start_line": 1,
        "end_line": 2,
        "lines": [
            "def calculate(value):",
            "    return value",
        ],
    }


def test_production_before_tests():
    context = [
        make_context("tests/test_calculate.py"),
        make_context("src/calculate.py"),
    ]

    selected = CoderAgent._select_context(
        context,
        "Fix calculate",
        max_chunks=1,
    )

    assert selected[0]["path"] == "src/calculate.py"


def test_production_before_vendor():
    context = [
        make_context("requests/packages/urllib3/error.py"),
        make_context("requests/api.py"),
    ]

    selected = CoderAgent._select_context(
        context,
        "Fix urllib3 error",
        max_chunks=1,
    )

    assert selected[0]["path"] == "requests/api.py"


def test_context_budget_is_respected():
    context = [
        make_context("src/a.py"),
        make_context("src/b.py"),
        make_context("src/c.py"),
    ]

    selected = CoderAgent._select_context(
        context,
        "Fix calculate",
        max_chunks=2,
    )

    assert len(selected) == 2


def test_rejects_duplicate_return():
    original = (
        "def calculate(price, discount):\n"
        "    return price + discount\n"
    )

    changed = (
        "def calculate(price, discount):\n"
        "    return price - discount\n"
        "    return price + discount\n"
    )

    with pytest.raises(ValueError, match="unreachable"):
        CoderAgent._validate_python_patch(
            "pricing.py",
            original,
            changed,
            [],
        )


def test_accepts_direct_return_replacement():
    original = (
        "def calculate(price, discount):\n"
        "    return price + discount\n"
    )

    changed = (
        "def calculate(price, discount):\n"
        "    return price - discount\n"
    )

    CoderAgent._validate_python_patch(
        "pricing.py",
        original,
        changed,
        [],
    )


def test_accepts_conditional_returns():
    original = (
        "def calculate(x):\n"
        "    return x\n"
    )

    changed = (
        "def calculate(x):\n"
        "    if x < 0:\n"
        "        return 0\n"
        "    return x\n"
    )

    CoderAgent._validate_python_patch(
        "calc.py",
        original,
        changed,
        [],
    )


def test_rejects_unreachable_after_raise():
    original = (
        "def calculate(x):\n"
        "    return x\n"
    )

    changed = (
        "def calculate(x):\n"
        "    raise ValueError('Invalid')\n"
        "    return x\n"
    )

    with pytest.raises(ValueError, match="unreachable"):
        CoderAgent._validate_python_patch(
            "calc.py",
            original,
            changed,
            [],
        )


def test_preserves_existing_unreachable_code():
    original = (
        "def calculate(x):\n"
        "    return x\n"
        "    print('existing')\n"
    )

    changed = (
        "def calculate(x):\n"
        "    return x + 1\n"
        "    print('existing')\n"
    )

    CoderAgent._validate_python_patch(
        "calc.py",
        original,
        changed,
        [],
    )
"""Validate RepoPilot's Docker sandbox."""

from pathlib import Path
from tempfile import TemporaryDirectory

from repopilot.sandbox.runner import DockerSandboxRunner


def main():
    print("=" * 60)
    print("RepoPilot — Docker Sandbox Validation")
    print("=" * 60)

    runner = DockerSandboxRunner(
        allow_local_fallback=False,
    )

    if not runner.is_docker_available():
        raise RuntimeError("Docker is unavailable.")

    print("Docker available: True")

    with TemporaryDirectory() as folder:
        root = Path(folder)

        (root / "calc.py").write_text(
            "def add(a, b):\n"
            "    return a + b\n",
            encoding="utf-8",
        )

        (root / "test_calc.py").write_text(
            "from calc import add\n\n"
            "def test_add():\n"
            "    assert add(2, 3) == 5\n",
            encoding="utf-8",
        )

        print("\n[1] Checking Python execution")

        result = runner.run(
            ["python", "--version"],
            workdir=root,
            read_only_root=True,
        )

        print(result.stdout)
        assert result.success, result.stderr

        print("[2] Checking non-root execution")

        result = runner.run(
            [
                "python",
                "-c",
                "import os; print(os.getuid()); "
                "assert os.getuid() != 0",
            ],
            workdir=root,
            read_only_root=True,
        )

        print("Container UID:", result.stdout.strip())
        assert result.success, result.stderr

        print("\n[3] Checking network isolation")

        result = runner.run(
            [
                "python",
                "-c",
                (
                    "import socket\n"
                    "interfaces = socket.if_nameindex()\n"
                    "print(interfaces)\n"
                    "assert all(name == 'lo' "
                    "for _, name in interfaces)\n"
                ),
            ],
            workdir=root,
            read_only_root=True,
        )

        print(result.stdout)

        assert result.success, result.stderr
        assert result.network_disabled

        print("[4] Running pytest inside Docker")

        result = runner.run(
            ["pytest", "-q"],
            workdir=root,
            read_only_root=True,
        )

        print(result.stdout)

        if result.stderr:
            print(result.stderr)

        assert result.success
        assert "1 passed" in result.stdout

        print("\n[5] Checking read-only root filesystem")

        result = runner.run(
            [
                "python",
                "-c",
                (
                    "import os\n"
                    "assert os.statvfs('/').f_flag & os.ST_RDONLY\n"
                    "print('Root filesystem is read-only')\n"
                ),
            ],
            workdir=root,
            read_only_root=True,
        )

        print(result.stdout)

        assert result.success, result.stderr

        print("=" * 60)
        print("DOCKER SANDBOX VALIDATION PASSED")
        print("=" * 60)


if __name__ == "__main__":
    main()
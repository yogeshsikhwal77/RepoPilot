import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[4]

WORKSPACE_ROOT = Path(
    os.getenv(
        "REPOPILOT_WORKSPACE",
        str(PROJECT_ROOT / "workspaces"),
    )
).expanduser().resolve()


ALLOWED_REPOSITORIES = {
    "demo_repo": PROJECT_ROOT / "demo_repo",
}


def discover_repositories() -> dict[str, Path]:
    repositories = dict(ALLOWED_REPOSITORIES)

    if not WORKSPACE_ROOT.is_dir():
        return repositories

    for directory in sorted(WORKSPACE_ROOT.iterdir()):
        if (
            not directory.is_dir()
            or directory.is_symlink()
            or directory.name.startswith(".")
            or directory.name in repositories
        ):
            continue

        resolved = directory.resolve()

        if resolved.parent != WORKSPACE_ROOT:
            continue

        repositories[directory.name] = resolved

    return repositories


def resolve_repository(repo_name: str) -> Path:
    repositories = discover_repositories()

    path = repositories.get(repo_name)

    if path is None:
        raise ValueError("Repository is not registered")

    if not path.is_dir():
        raise FileNotFoundError(
            "Registered repository does not exist"
        )

    return path.resolve()


def list_repositories() -> list[dict]:
    return [
        {
            "name": name,
            "available": path.is_dir(),
        }
        for name, path in discover_repositories().items()
    ]
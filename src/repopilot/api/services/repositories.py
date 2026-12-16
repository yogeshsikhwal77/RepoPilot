from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[4]


ALLOWED_REPOSITORIES = {
    "demo_repo": PROJECT_ROOT / "demo_repo",
}


def resolve_repository(repo_name: str) -> Path:
    path = ALLOWED_REPOSITORIES.get(repo_name)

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
        for name, path in ALLOWED_REPOSITORIES.items()
    ]
"""Desktop-only folder selection. Clients receive an opaque, temporary handle."""
import json
import os
import secrets
import stat
import subprocess
import sys
from pathlib import Path
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

_dialog_lock = Lock()

# Tk must run on a main thread. Never interpolate request data into this code.
_DIALOG = """
import json
import tkinter as tk
from tkinter import filedialog

root = tk.Tk()
root.withdraw()
root.attributes("-topmost", True)
folder = filedialog.askdirectory(
    parent=root, mustexist=True, title="RepoPilot - Choose a trusted Python project"
)
root.destroy()
print(json.dumps(folder or ""))
"""


def require_desktop(request: Request):
    if (
        not request.client or request.client.host not in {"127.0.0.1", "::1"}
        or request.headers.get("origin") not in {
            "http://localhost:5173", "http://127.0.0.1:5173",
            "http://localhost:8000", "http://127.0.0.1:8000",
        }
    ):
        raise HTTPException(403, "Open RepoPilot on the local desktop.")


def choose_directory():
    result = subprocess.run(
        [sys.executable, "-I", "-c", _DIALOG],
        capture_output=True, timeout=120, check=True,
    )
    return json.loads(result.stdout)


def validate_project(path: Path):
    if path == path.parent or path == Path.home().resolve() or not path.is_dir():
        raise HTTPException(400, "Choose a Python project folder.")
    found = False

    def inaccessible(_error):
        raise HTTPException(400, "Cannot read this project.")

    for root, dirs, files in os.walk(path, onerror=inaccessible):
        dirs[:] = [d for d in dirs if d not in {
            ".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", ".repos"
        }]
        for name in dirs + files:
            info = (Path(root) / name).lstat()
            if stat.S_ISLNK(info.st_mode) or (
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                raise HTTPException(400, "Choose a project without linked files or folders.")
        found |= any(name.endswith(".py") for name in files)
    if not found:
        raise HTTPException(400, "No Python files found in this folder.")


def pick_project(request: Request):
    require_desktop(request)
    if not _dialog_lock.acquire(blocking=False):
        raise HTTPException(409, "A folder picker is already open.")
    try:
        folder = choose_directory()
        if not folder:
            return None
        path = Path(folder).resolve(strict=True)
        validate_project(path)
        token = secrets.token_urlsafe(32)
        now = monotonic()
        state = request.app.state
        selections = getattr(state, "folder_selections", {})
        state.folder_selections = {
            key: item for key, item in selections.items() if item[1] > now
        }
        state.folder_selections[token] = (path, now + 1800)
        return {"name": path.name, "token": token}
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Folder selection timed out. Try again.") from None
    except (OSError, subprocess.SubprocessError, ValueError):
        raise HTTPException(503, "Check folder access and run the API with desktop Python and Tk.") from None
    finally:
        _dialog_lock.release()


def resolve_project(request: Request, token: str, name: str) -> Path:
    require_desktop(request)
    selections = getattr(request.app.state, "folder_selections", {})
    path, expiry = selections.get(token, (None, 0))
    try:
        if not path or expiry <= monotonic() or path.name != name or path.resolve() != path:
            raise HTTPException(400, "Choose the project folder again.")
        validate_project(path)
        return path
    except (OSError, RuntimeError):
        raise HTTPException(400, "Folder unavailable. Choose the project again.") from None

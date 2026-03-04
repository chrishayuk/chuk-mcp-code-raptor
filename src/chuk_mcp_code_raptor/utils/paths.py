"""Path resolution and validation — one place for all path logic."""

from __future__ import annotations

from pathlib import Path


def resolve_repo_path(raw: str, repo_root: Path) -> Path:
    """Resolve a user-supplied path relative to the repo root.

    Handles both absolute and relative paths. Raises ValueError
    if the resolved path escapes the repo boundary.
    """
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    resolved = candidate.resolve()

    repo_resolved = repo_root.resolve()
    if not resolved.is_relative_to(repo_resolved):
        msg = f"Path {resolved} is outside repository root {repo_resolved}"
        raise ValueError(msg)

    return resolved


def relative_to_repo(absolute: Path, repo_root: Path) -> Path:
    """Return a path relative to the repo root."""
    return absolute.resolve().relative_to(repo_root.resolve())


def should_exclude(path: Path, patterns: list[str]) -> bool:
    """Check if a path matches any exclusion pattern."""
    path_str = str(path)
    for pattern in patterns:
        if pattern.startswith("*"):
            # Suffix match (e.g. "*.egg-info")
            if path_str.endswith(pattern[1:]):
                return True
        else:
            # Component match (e.g. "node_modules", ".git")
            if pattern in path.parts:
                return True
    return False

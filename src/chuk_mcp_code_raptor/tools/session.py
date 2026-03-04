"""Session tools — project selection.

set_project : set the active project directory and build the index
"""

from __future__ import annotations

import time
from pathlib import Path

from chuk_mcp_server import tool

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.state import get_env_project_path, has_state, initialize_state


@tool(destructive_hint=False, idempotent_hint=True)
async def set_project(project_path: str = "") -> str:
    """Set the active project directory and build the code index. If project_path is omitted, uses the CODE_RAPTOR_PROJECT environment variable. Must be called before any other tool."""
    # Resolve the path
    resolved: Path
    if project_path:
        resolved = Path(project_path).expanduser().resolve()
    else:
        env_path = get_env_project_path()
        if env_path is None:
            return (
                "No project_path provided and CODE_RAPTOR_PROJECT is not set. "
                "Pass a path or set the environment variable."
            )
        resolved = env_path

    if not resolved.is_dir():
        return f"Not a directory: {resolved}"

    # Skip re-indexing if already pointing at the same project
    if has_state():
        from chuk_mcp_code_raptor.state import get_state

        existing = get_state()
        if existing.config.target_repo == resolved and existing.initialized:
            return (
                f"Already indexed: {resolved} "
                f"({existing.project_info.file_count} files, "
                f"{len(existing.chunks)} chunks)"
            )

    start = time.monotonic()

    config = ServerConfig(target_repo=resolved)
    state = await initialize_state(config)

    elapsed_ms = int((time.monotonic() - start) * 1000)

    return (
        f"Project set: {resolved}\n"
        f"Files indexed: {state.project_info.file_count}\n"
        f"Chunks created: {len(state.chunks)}\n"
        f"Duration: {elapsed_ms}ms"
    )

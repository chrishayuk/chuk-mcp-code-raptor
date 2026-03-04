"""Maintenance tools — index management.

reindex      : rebuild the full RAPTOR index and CPG from scratch
reindex_file : incrementally update the index after a file changes externally
"""

from __future__ import annotations

import time

from chuk_mcp_server import tool

from chuk_mcp_code_raptor.models.maintenance import FileReindexResult, ReindexResult
from chuk_mcp_code_raptor.state import get_state
from chuk_mcp_code_raptor.utils.paths import resolve_repo_path


@tool(destructive_hint=False, idempotent_hint=True)
async def reindex() -> str:
    """Rebuild the full RAPTOR index and Code Property Graph for the repository. Use after major changes or when the index seems stale."""
    state = get_state()
    start = time.monotonic()

    await state.reinitialize()

    elapsed_ms = int((time.monotonic() - start) * 1000)

    result = ReindexResult(
        files_indexed=state.project_info.file_count,
        chunks_created=len(state.chunks),
        duration_ms=elapsed_ms,
    )
    return result.model_dump_json()


@tool(destructive_hint=False, idempotent_hint=True)
async def reindex_file(path: str) -> str:
    """Incrementally update the index after a file has been modified, created, or deleted externally. Call this after editing files with the client's built-in tools."""
    state = get_state()
    resolved = resolve_repo_path(path, state.config.target_repo)
    start = time.monotonic()

    from chuk_mcp_code_raptor.indexing.pipeline import update_file

    added, updated, removed = await update_file(resolved, state)

    elapsed_ms = int((time.monotonic() - start) * 1000)

    result = FileReindexResult(
        path=resolved,
        chunks_updated=updated,
        chunks_added=added,
        chunks_removed=removed,
        duration_ms=elapsed_ms,
    )
    return result.model_dump_json()

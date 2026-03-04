"""Orient tools — project awareness.

get_project_info : detect language, framework, package manager, test framework
get_outline      : extract symbols (classes, functions, methods) with line numbers
"""

from __future__ import annotations

from pathlib import Path

from chuk_mcp_server import tool

from chuk_mcp_code_raptor.indexing.converters import chunk_to_symbol_info
from chuk_mcp_code_raptor.models.orient import OutlineResult
from chuk_mcp_code_raptor.state import get_state
from chuk_mcp_code_raptor.utils.async_bridge import run_sync
from chuk_mcp_code_raptor.utils.paths import resolve_repo_path


@tool(read_only_hint=True)
async def get_project_info() -> str:
    """Detect language, framework, package manager, test framework, and entry points for the indexed repository."""
    state = get_state()
    return state.project_info.model_dump_json()


@tool(read_only_hint=True)
async def get_outline(path: str) -> str:
    """Extract all symbols (classes, functions, methods, imports) with line numbers and signatures from a file or directory."""
    state = get_state()
    resolved = resolve_repo_path(path, state.config.target_repo)

    is_dir = await run_sync(resolved.is_dir)

    # Collect chunks matching this file or directory
    matching_chunks = []
    for chunk in state.chunks.values():
        chunk_path = Path(chunk.file_path).resolve()
        if is_dir:
            if chunk_path.is_relative_to(resolved):
                matching_chunks.append(chunk)
        else:
            if chunk_path == resolved:
                matching_chunks.append(chunk)

    # Sort by file path then line number
    matching_chunks.sort(key=lambda c: (c.file_path, c.start_line))

    # Convert to symbols, filtering out None
    symbols = [
        sym
        for chunk in matching_chunks
        if (sym := chunk_to_symbol_info(chunk, state.config.target_repo)) is not None
    ]

    language = matching_chunks[0].language if matching_chunks else None

    result = OutlineResult(path=resolved, symbols=symbols, language=language)
    return result.model_dump_json()

"""Find tools — search and discovery.

search_semantic : RAPTOR-powered semantic search with query routing
find_symbol     : AST-based symbol lookup by name and kind
find_references : CPG-powered reference finding for impact analysis
"""

from __future__ import annotations

from pathlib import Path

from chuk_mcp_server import tool

from chuk_mcp_code_raptor.constants import (
    DEFAULT_MAX_RESULTS,
    DEFAULT_TOKEN_BUDGET,
    RelationshipKind,
    SymbolKind,
)
from chuk_mcp_code_raptor.indexing.converters import (
    chunk_to_reference,
    chunk_to_symbol_match,
    find_chunk_by_target,
    get_chunk_identifier,
    get_chunk_kind,
    graph_type_to_relationship,
    search_dict_to_semantic_search_result,
)
from chuk_mcp_code_raptor.models.find import (
    FindReferencesResult,
    FindSymbolResult,
)
from chuk_mcp_code_raptor.protocols import SemanticChunkLike
from chuk_mcp_code_raptor.state import get_state
from chuk_mcp_code_raptor.utils.async_bridge import run_sync


@tool(read_only_hint=True)
async def search_semantic(
    query: str,
    max_results: int = DEFAULT_MAX_RESULTS,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
) -> str:
    """Semantic search across the codebase using RAPTOR hierarchical indexing. Automatically routes architectural vs implementation queries to the right abstraction level."""
    state = get_state()
    raw = await run_sync(
        state.raptor_builder.intelligent_search,
        query,
        max_results,
        token_budget,  # maps to max_tokens param
    )
    result = search_dict_to_semantic_search_result(query, raw)
    return result.model_dump_json()


@tool(read_only_hint=True)
async def find_symbol(
    name: str,
    kind: str = "",
) -> str:
    """Find a symbol (class, function, method, variable) by name. Supports exact and fuzzy matching."""
    state = get_state()

    kind_filter: SymbolKind | None = None
    if kind:
        try:
            kind_filter = SymbolKind(kind)
        except ValueError:
            pass

    name_lower = name.lower()
    matches = []

    for chunk in state.chunks.values():
        identifier = get_chunk_identifier(chunk)
        if not identifier:
            continue

        if kind_filter and get_chunk_kind(chunk) != kind_filter:
            continue

        # Scoring: exact > case-insensitive > substring
        id_lower = identifier.lower()
        score = 0.0
        if identifier == name:
            score = 1.0
        elif id_lower == name_lower:
            score = 0.9
        elif name_lower in id_lower:
            score = 0.7
        elif id_lower in name_lower:
            score = 0.5

        if score > 0:
            matches.append(chunk_to_symbol_match(chunk, score))

    matches.sort(key=lambda m: m.score, reverse=True)

    result = FindSymbolResult(
        query=name,
        kind_filter=kind_filter,
        matches=matches[:DEFAULT_MAX_RESULTS],
    )
    return result.model_dump_json()


@tool(read_only_hint=True)
async def find_references(
    symbol_name: str,
    file_path: str = "",
) -> str:
    """Find all references to a symbol across the codebase. Uses the Code Property Graph for accurate results."""
    state = get_state()

    # Find the definition chunk
    definition_chunk = _find_definition(symbol_name, file_path)

    references = []
    definition_file: Path | None = None

    if definition_chunk:
        definition_file = Path(definition_chunk.file_path)

        # Query CPG across relevant graph types
        from chuk_code_raptor.graph.models import GraphType

        seen_ids: set[str] = set()
        for graph_type in (GraphType.CALL_GRAPH, GraphType.IMPORT_GRAPH, GraphType.DATA_FLOW):
            neighbors = await run_sync(
                state.cpg.get_neighbors,
                definition_chunk.id,
                graph_type,
                "both",
                2,
            )
            rel = graph_type_to_relationship(graph_type.value)
            for neighbor_id in neighbors:
                if neighbor_id in seen_ids or neighbor_id == definition_chunk.id:
                    continue
                seen_ids.add(neighbor_id)
                neighbor = state.chunks.get(neighbor_id)
                if neighbor:
                    references.append(chunk_to_reference(neighbor, rel))

    # Fallback: text scan if CPG found nothing
    if not references:
        name_lower = symbol_name.lower()
        for chunk in state.chunks.values():
            if definition_chunk and chunk.id == definition_chunk.id:
                continue
            if name_lower in chunk.content.lower():
                references.append(
                    chunk_to_reference(chunk, RelationshipKind.TEXT_REFERENCE),
                )

    result = FindReferencesResult(
        symbol_name=symbol_name,
        definition_file=definition_file,
        references=references,
        total_references=len(references),
    )
    return result.model_dump_json()


# ── Helpers ─────────────────────────────────────────────────────────────────


def _find_definition(symbol_name: str, file_path: str) -> SemanticChunkLike | None:
    """Find the definition chunk, optionally constrained to a file."""
    state = get_state()

    if file_path:
        from chuk_mcp_code_raptor.utils.paths import resolve_repo_path

        resolved = resolve_repo_path(file_path, state.config.target_repo)
        for chunk in state.chunks.values():
            if (
                get_chunk_identifier(chunk) == symbol_name
                and Path(chunk.file_path).resolve() == resolved
            ):
                return chunk
        return None

    return find_chunk_by_target(symbol_name, state.chunks, state.config.target_repo)

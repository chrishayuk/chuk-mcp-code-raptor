"""Converters: chuk-code-raptor types → our Pydantic models.

Tools never touch raw dicts — they call a converter and get a Pydantic
model, which they serialize with ``.model_dump_json()``.

This module also provides shared chunk-access utilities used across
tool handlers so that ``getattr`` / ``.get()`` patterns live in one place.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chuk_mcp_code_raptor.constants import (
    QueryLevel,
    QueryType,
    RelationshipKind,
    SymbolKind,
)
from chuk_mcp_code_raptor.models.find import (
    ReferenceLocation,
    SemanticMatch,
    SemanticSearchResult,
    SymbolMatch,
)
from chuk_mcp_code_raptor.models.orient import SymbolInfo
from chuk_mcp_code_raptor.models.understand import (
    DependencyNode,
    HierarchyContext,
    HierarchyStep,
)
from chuk_mcp_code_raptor.protocols import SemanticChunkLike

# ── Enum mapping tables ────────────────────────────────────────────────────

_RAPTOR_LEVEL_TO_QUERY_LEVEL: dict[int, QueryLevel] = {
    0: QueryLevel.CHUNK,
    1: QueryLevel.FILE,
    2: QueryLevel.MODULE,
    3: QueryLevel.REPOSITORY,
}

_QUERY_TYPE_MAP: dict[str, QueryType] = {
    "architectural": QueryType.ARCHITECTURAL,
    "implementation": QueryType.IMPLEMENTATION,
    "relationship": QueryType.RELATIONSHIP,
    "api": QueryType.API,
    "quality": QueryType.QUALITY,
    "general": QueryType.GENERAL,
}

_CHUNK_TYPE_TO_SYMBOL_KIND: dict[str, SymbolKind] = {
    "function": SymbolKind.FUNCTION,
    "function_definition": SymbolKind.FUNCTION,
    "class": SymbolKind.CLASS,
    "class_definition": SymbolKind.CLASS,
    "method": SymbolKind.METHOD,
    "import": SymbolKind.IMPORT,
    "import_statement": SymbolKind.IMPORT,
    "variable": SymbolKind.VARIABLE,
    "assignment": SymbolKind.VARIABLE,
    "constant": SymbolKind.CONSTANT,
    "module": SymbolKind.MODULE,
    "property": SymbolKind.PROPERTY,
}

_GRAPH_TYPE_TO_RELATIONSHIP: dict[str, RelationshipKind] = {
    "call_graph": RelationshipKind.CALL_GRAPH,
    "data_flow": RelationshipKind.DATA_FLOW,
    "import_graph": RelationshipKind.IMPORT_GRAPH,
    "calls": RelationshipKind.CALLS,
    "imports": RelationshipKind.IMPORTS,
    "uses": RelationshipKind.USES,
}


# ── Enum converters ────────────────────────────────────────────────────────


def raptor_level_to_query_level(raptor_level: int | Any) -> QueryLevel:
    """Convert RAPTOR hierarchy level (int or enum) to our QueryLevel."""
    val = raptor_level.value if hasattr(raptor_level, "value") else int(raptor_level)
    return _RAPTOR_LEVEL_TO_QUERY_LEVEL.get(val, QueryLevel.CHUNK)


def raptor_query_type_to_ours(qt_str: str) -> QueryType:
    """Convert a query-type string to our QueryType enum."""
    return _QUERY_TYPE_MAP.get(qt_str.lower(), QueryType.GENERAL)


def chunk_type_to_symbol_kind(chunk_type_str: str) -> SymbolKind:
    """Convert a chunk_type string to our SymbolKind enum."""
    return _CHUNK_TYPE_TO_SYMBOL_KIND.get(chunk_type_str.lower(), SymbolKind.FUNCTION)


def graph_type_to_relationship(graph_type_value: str) -> RelationshipKind:
    """Convert a GraphType enum value string to our RelationshipKind."""
    return _GRAPH_TYPE_TO_RELATIONSHIP.get(
        graph_type_value,
        RelationshipKind.TEXT_REFERENCE,
    )


# ── Shared chunk-access utilities ──────────────────────────────────────────


def get_chunk_identifier(chunk: SemanticChunkLike) -> str:
    """Extract the symbol identifier from a chunk, or empty string."""
    return str(chunk.metadata.get("identifier", "") or "")


def get_chunk_kind(chunk: SemanticChunkLike) -> SymbolKind:
    """Extract the SymbolKind from a chunk's chunk_type."""
    ct = chunk.chunk_type
    ct_str = ct.value if hasattr(ct, "value") else str(ct)
    return chunk_type_to_symbol_kind(ct_str)


def find_chunk_by_target(
    target: str,
    chunks: dict[str, SemanticChunkLike],
    repo_root: Path,
) -> SemanticChunkLike | None:
    """Find a chunk by symbol identifier name or file path.

    Shared by ``find_references``, ``get_context``, and ``get_dependencies``.
    """
    # Try as symbol identifier first
    for chunk in chunks.values():
        if get_chunk_identifier(chunk) == target:
            return chunk

    # Try as file path
    try:
        from chuk_mcp_code_raptor.utils.paths import resolve_repo_path

        resolved = resolve_repo_path(target, repo_root)
        for chunk in chunks.values():
            if Path(chunk.file_path).resolve() == resolved:
                return chunk
    except (ValueError, OSError):
        pass

    return None


def chunk_to_reference(
    chunk: SemanticChunkLike,
    relationship: RelationshipKind,
) -> ReferenceLocation:
    """Convert a chunk to a ReferenceLocation."""
    return ReferenceLocation(
        file_path=Path(chunk.file_path),
        line=chunk.start_line,
        context=chunk.content[:120] if chunk.content else "",
        relationship=relationship,
    )


def chunk_to_symbol_match(chunk: SemanticChunkLike, score: float) -> SymbolMatch:
    """Convert a chunk to a SymbolMatch."""
    return SymbolMatch(
        name=get_chunk_identifier(chunk),
        kind=get_chunk_kind(chunk),
        file_path=Path(chunk.file_path),
        line=chunk.start_line,
        score=score,
    )


def chunk_to_dep_node(
    chunk_id: str,
    chunks: dict[str, SemanticChunkLike],
) -> DependencyNode:
    """Convert a chunk ID to a DependencyNode."""
    chunk = chunks.get(chunk_id)
    if chunk:
        return DependencyNode(
            name=get_chunk_identifier(chunk) or chunk_id,
            file_path=Path(chunk.file_path),
            kind=get_chunk_kind(chunk),
        )
    return DependencyNode(name=chunk_id)


# ── Search result converters ───────────────────────────────────────────────


def search_result_to_semantic_match(result: dict[str, Any]) -> SemanticMatch:
    """Convert one entry from RaptorBuilder.intelligent_search() results."""
    metadata = result.get("metadata", {})
    file_path_raw = result.get("file_path") or metadata.get("file_path", "")
    level_val = result.get("level", 0)

    return SemanticMatch(
        file_path=Path(file_path_raw) if file_path_raw else Path("."),
        start_line=metadata.get("start_line", 0),
        end_line=metadata.get("end_line", 0),
        content=result.get("content", ""),
        summary=result.get("summary"),
        score=result.get("score", 0.0),
        level=raptor_level_to_query_level(level_val),
    )


def search_dict_to_semantic_search_result(
    query: str,
    raw: dict[str, Any],
) -> SemanticSearchResult:
    """Convert full intelligent_search() return dict to SemanticSearchResult."""
    matches = [search_result_to_semantic_match(r) for r in raw.get("results", [])]
    return SemanticSearchResult(
        query=query,
        query_type=raptor_query_type_to_ours(raw.get("query_type", "general")),
        matches=matches,
        token_usage=raw.get("tokens_used", 0),
    )


# ── Symbol / outline converters ────────────────────────────────────────────


def chunk_to_symbol_info(chunk: SemanticChunkLike, repo_root: Path) -> SymbolInfo | None:
    """Convert a SemanticChunk to a SymbolInfo for get_outline.

    Returns None if the chunk has no meaningful identifier.
    """
    identifier = get_chunk_identifier(chunk)
    if not identifier:
        first_line = (chunk.content or "").split("\n")[0].strip()
        if not first_line:
            return None
        identifier = first_line[:80]

    kind = get_chunk_kind(chunk)

    return SymbolInfo(
        name=identifier,
        kind=kind,
        file_path=Path(chunk.file_path),
        start_line=chunk.start_line,
        end_line=chunk.end_line,
        signature=_extract_signature(chunk.content, kind),
        docstring=_extract_docstring(chunk.content),
    )


# ── Hierarchy context converter ────────────────────────────────────────────


def hierarchy_context_dict_to_model(
    target: str,
    raw: dict[str, Any],
) -> HierarchyContext:
    """Convert RaptorBuilder.get_hierarchical_context() to HierarchyContext."""
    steps: list[HierarchyStep] = []
    for entry in raw.get("hierarchy_path", []):
        level_val = entry.get("level", 0)
        steps.append(
            HierarchyStep(
                level=raptor_level_to_query_level(level_val),
                name=entry.get("title", entry.get("name", "")),
                summary=entry.get("summary"),
            )
        )

    arch_ctx = raw.get("architectural_context", {})
    related = raw.get("related_chunks", [])

    return HierarchyContext(
        target=target,
        hierarchy_path=steps,
        related_components=related if isinstance(related, list) else [],
        architectural_role=arch_ctx.get("importance_level") if isinstance(arch_ctx, dict) else None,
        impact_scope=arch_ctx.get("impact_scope", 0) if isinstance(arch_ctx, dict) else 0,
    )


# ── Private helpers ─────────────────────────────────────────────────────────


def _extract_signature(content: str, kind: SymbolKind) -> str | None:
    """Extract the signature line (def/class header) from chunk content."""
    for line in content.split("\n"):
        stripped = line.strip()
        if kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) and stripped.startswith("def "):
            return stripped.rstrip(":")
        if kind == SymbolKind.CLASS and stripped.startswith("class "):
            return stripped.rstrip(":")
    return None


def _extract_docstring(content: str) -> str | None:
    """Extract the first triple-quoted docstring from content."""
    lines = content.split("\n")
    in_docstring = False
    docstring_lines: list[str] = []
    delimiter: str | None = None

    for line in lines:
        stripped = line.strip()
        if not in_docstring:
            for delim in ('"""', "'''"):
                if stripped.startswith(delim):
                    delimiter = delim
                    if stripped.count(delim) >= 2 and len(stripped) > 6:
                        return stripped[3:-3].strip()
                    in_docstring = True
                    docstring_lines.append(stripped[3:])
                    break
        else:
            if delimiter and delimiter in stripped:
                idx = stripped.index(delimiter)
                docstring_lines.append(stripped[:idx])
                return "\n".join(docstring_lines).strip()
            docstring_lines.append(stripped)

    return None

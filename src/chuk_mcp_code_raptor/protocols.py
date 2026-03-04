"""Protocols for external types that cross module boundaries.

chuk-code-raptor exposes dataclasses and plain dicts. Rather than
typing everything as ``Any``, we define structural protocols that
describe the exact interface we depend on. This gives type safety
without coupling to concrete classes.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


# ── SemanticChunk ───────────────────────────────────────────────────────────


@runtime_checkable
class SemanticChunkLike(Protocol):
    """The subset of SemanticChunk that our code actually uses."""

    id: str
    file_path: str
    content: str
    start_line: int
    end_line: int
    chunk_type: object  # str or enum — we call str() / .value on it
    language: str | None
    metadata: dict[str, object]

    def get_embedding_text(self, include_context: bool = True) -> str: ...
    def set_embedding(self, embedding: list[float], model: str, version: int = 1) -> None: ...


# ── ChunkingEngine ─────────────────────────────────────────────────────────


@runtime_checkable
class ChunkingEngineLike(Protocol):
    """The subset of ChunkingEngine that our code actually uses."""

    def chunk_file(
        self, file_path: str, language: str | None = None, content: str | None = None
    ) -> list[SemanticChunkLike]: ...


# ── RaptorBuilder ──────────────────────────────────────────────────────────


@runtime_checkable
class RaptorBuilderLike(Protocol):
    """The subset of RaptorBuilder that our code actually uses."""

    def build_from_chunks(self, chunks: list[SemanticChunkLike]) -> dict[str, object]: ...
    def intelligent_search(
        self, query: str, max_results: int = 10, max_tokens: int = 8000
    ) -> dict[str, object]: ...
    def get_hierarchical_context(self, chunk_id: str) -> dict[str, object]: ...
    def update_from_changes(self, changed_chunks: list[SemanticChunkLike]) -> dict[str, object]: ...


# ── CodePropertyGraph ──────────────────────────────────────────────────────


@runtime_checkable
class CodePropertyGraphLike(Protocol):
    """The subset of CodePropertyGraph that our code actually uses."""

    def add_or_update_chunk(self, chunk: SemanticChunkLike) -> bool: ...
    def remove_chunk(self, chunk_id: str) -> bool: ...
    def get_neighbors(
        self,
        node_id: str,
        graph_type: object | None = None,
        direction: str = "both",
        max_distance: int = 1,
    ) -> set[str]: ...


# ── CPGBuilder ─────────────────────────────────────────────────────────────


@runtime_checkable
class CPGBuilderLike(Protocol):
    """The subset of CPGBuilder that our code actually uses."""

    def build_from_chunks(
        self,
        chunks: list[SemanticChunkLike],
        include_semantic_edges: bool = True,
        include_quality_edges: bool = True,
        include_pattern_edges: bool = True,
    ) -> CodePropertyGraphLike: ...

"""Models for Find tools — search and discovery."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from chuk_mcp_code_raptor.constants import (
    QueryLevel,
    QueryType,
    RelationshipKind,
    SymbolKind,
)


# ---------------------------------------------------------------------------
# search_text
# ---------------------------------------------------------------------------


class TextMatch(BaseModel):
    """A single exact-text match."""

    file_path: Path
    line: int
    column: int = 0
    content: str
    context_before: list[str] = Field(default_factory=list)
    context_after: list[str] = Field(default_factory=list)


class TextSearchResult(BaseModel):
    """Structured result from search_text."""

    query: str
    matches: list[TextMatch] = Field(default_factory=list)
    total_matches: int = 0
    files_searched: int = 0


# ---------------------------------------------------------------------------
# search_semantic
# ---------------------------------------------------------------------------


class SemanticMatch(BaseModel):
    """A single semantic-search hit from the RAPTOR hierarchy."""

    file_path: Path
    start_line: int = 0
    end_line: int = 0
    content: str = ""
    summary: str | None = None
    score: float = 0.0
    level: QueryLevel = QueryLevel.CHUNK


class SemanticSearchResult(BaseModel):
    """Structured result from search_semantic."""

    query: str
    query_type: QueryType = QueryType.GENERAL
    matches: list[SemanticMatch] = Field(default_factory=list)
    level: QueryLevel = QueryLevel.FILE
    token_usage: int = 0


# ---------------------------------------------------------------------------
# find_symbol
# ---------------------------------------------------------------------------


class SymbolMatch(BaseModel):
    """A symbol that matched a name query."""

    name: str
    kind: SymbolKind
    file_path: Path
    line: int
    signature: str | None = None
    score: float = 1.0  # 1.0 = exact, <1.0 = fuzzy


class FindSymbolResult(BaseModel):
    """Structured result from find_symbol."""

    query: str
    kind_filter: SymbolKind | None = None
    matches: list[SymbolMatch] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# find_references
# ---------------------------------------------------------------------------


class ReferenceLocation(BaseModel):
    """A single site where a symbol is referenced."""

    file_path: Path
    line: int
    column: int = 0
    context: str = ""
    relationship: RelationshipKind | None = None


class FindReferencesResult(BaseModel):
    """Structured result from find_references."""

    symbol_name: str
    definition_file: Path | None = None
    references: list[ReferenceLocation] = Field(default_factory=list)
    total_references: int = 0

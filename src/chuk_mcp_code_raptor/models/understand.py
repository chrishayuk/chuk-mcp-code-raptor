"""Models for Understand tools — context and relationships."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from chuk_mcp_code_raptor.constants import QueryLevel, SymbolKind


# ---------------------------------------------------------------------------
# read_file
# ---------------------------------------------------------------------------


class FileContent(BaseModel):
    """A (possibly windowed) view of a file's content."""

    path: Path
    content: str
    start_line: int = 1
    end_line: int = 0
    total_lines: int = 0
    language: str | None = None


# ---------------------------------------------------------------------------
# get_context
# ---------------------------------------------------------------------------


class HierarchyStep(BaseModel):
    """One level in the RAPTOR hierarchy path."""

    level: QueryLevel
    name: str
    summary: str | None = None


class HierarchyContext(BaseModel):
    """Full hierarchical context for a symbol or file."""

    target: str
    hierarchy_path: list[HierarchyStep] = Field(default_factory=list)
    related_components: list[str] = Field(default_factory=list)
    architectural_role: str | None = None
    impact_scope: int = 0  # number of affected components


# ---------------------------------------------------------------------------
# get_dependencies
# ---------------------------------------------------------------------------


class DependencyNode(BaseModel):
    """A single node in the dependency graph."""

    name: str
    file_path: Path | None = None
    kind: SymbolKind | None = None


class DependencyGraph(BaseModel):
    """Directed dependency graph for a symbol or file."""

    target: str
    imports: list[DependencyNode] = Field(default_factory=list)
    imported_by: list[DependencyNode] = Field(default_factory=list)
    uses: list[DependencyNode] = Field(default_factory=list)
    used_by: list[DependencyNode] = Field(default_factory=list)

"""Models for Orient tools — project awareness."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from chuk_mcp_code_raptor.constants import (
    Framework,
    Language,
    PackageManager,
    SymbolKind,
    TestFramework,
)


# ---------------------------------------------------------------------------
# get_project_info
# ---------------------------------------------------------------------------


class ProjectInfo(BaseModel):
    """Top-level project metadata detected by scanning the repository."""

    name: str
    root_path: Path
    languages: list[Language] = Field(default_factory=list)
    framework: Framework | None = None
    package_manager: PackageManager | None = None
    test_framework: TestFramework | None = None
    entry_points: list[str] = Field(default_factory=list)
    file_count: int = 0
    directory_count: int = 0


# ---------------------------------------------------------------------------
# list_files
# ---------------------------------------------------------------------------


class FileEntry(BaseModel):
    """A single file or directory in the listing."""

    path: Path
    size_bytes: int = 0
    modified_at: datetime | None = None
    is_directory: bool = False


class ListFilesResult(BaseModel):
    """Structured result from list_files."""

    root: Path
    entries: list[FileEntry] = Field(default_factory=list)
    total_files: int = 0
    total_directories: int = 0


# ---------------------------------------------------------------------------
# get_outline
# ---------------------------------------------------------------------------


class SymbolInfo(BaseModel):
    """A single symbol extracted from source code."""

    name: str
    kind: SymbolKind
    file_path: Path
    start_line: int
    end_line: int
    signature: str | None = None
    docstring: str | None = None


class OutlineResult(BaseModel):
    """All symbols in a file or directory."""

    path: Path
    symbols: list[SymbolInfo] = Field(default_factory=list)
    language: str | None = None

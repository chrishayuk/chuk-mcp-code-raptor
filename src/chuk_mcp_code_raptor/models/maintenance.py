"""Models for Maintenance tools — index management."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel


class ReindexResult(BaseModel):
    """Result of a full repository reindex."""

    files_indexed: int = 0
    chunks_created: int = 0
    duration_ms: int = 0


class FileReindexResult(BaseModel):
    """Result of reindexing a single file after external modification."""

    path: Path
    chunks_updated: int = 0
    chunks_added: int = 0
    chunks_removed: int = 0
    duration_ms: int = 0

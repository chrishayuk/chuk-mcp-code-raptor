"""Indexing pipeline — orchestrates scan → chunk → embed → RAPTOR → CPG.

Two public functions:
  ``build_index``  — full build from scratch
  ``update_file``  — incremental single-file update
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.indexing.providers.embeddings import EmbeddingProvider
from chuk_mcp_code_raptor.models.orient import ProjectInfo
from chuk_mcp_code_raptor.protocols import (
    ChunkingEngineLike,
    CodePropertyGraphLike,
    CPGBuilderLike,
    RaptorBuilderLike,
    SemanticChunkLike,
)
from chuk_mcp_code_raptor.utils.async_bridge import run_sync
from chuk_mcp_code_raptor.utils.paths import should_exclude

if TYPE_CHECKING:
    from chuk_mcp_code_raptor.state import ServerState

logger = logging.getLogger(__name__)

_EMBED_BATCH_SIZE = 64

# Binary / non-source extensions to skip unconditionally
_BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".so",
        ".dll",
        ".exe",
        ".bin",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".ico",
        ".bmp",
        ".svg",
        ".webp",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".zip",
        ".tar",
        ".gz",
        ".bz2",
        ".xz",
        ".7z",
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".mp3",
        ".mp4",
        ".wav",
        ".avi",
        ".mov",
        ".sqlite",
        ".db",
    }
)


# ── Public result type ──────────────────────────────────────────────────────


class IndexResult(BaseModel):
    """All artifacts produced by ``build_index``."""

    model_config = {"arbitrary_types_allowed": True}

    chunking_engine: ChunkingEngineLike
    raptor_builder: RaptorBuilderLike
    cpg: CodePropertyGraphLike
    cpg_builder: CPGBuilderLike
    embed_provider: EmbeddingProvider
    chunks: dict[str, SemanticChunkLike] = Field(default_factory=dict)
    files_indexed: int = 0
    duration_ms: int = 0


# ── Full build ──────────────────────────────────────────────────────────────


async def build_index(config: ServerConfig, project_info: ProjectInfo) -> IndexResult:
    """Build the full index for a repository."""
    from chuk_code_raptor.chunking.engine import ChunkingEngine
    from chuk_code_raptor.graph.builder import CPGBuilder
    from chuk_code_raptor.raptor.builder import RaptorBuilder

    start = time.monotonic()

    # 1. Create embedding provider
    embed_provider = _create_embed_provider(config)

    # 2. Create the chunking engine (sync — no required args)
    engine = ChunkingEngine()

    # 3. Collect source files (sync walk — run in executor)
    source_files = await run_sync(
        _collect_source_files,
        project_info.root_path,
        config.exclude_patterns,
        config.max_file_size_bytes,
    )
    logger.info("Found %d source files to index", len(source_files))

    # 4. Chunk all files
    all_chunks: list[SemanticChunkLike] = []
    files_indexed = 0
    for file_path in source_files:
        try:
            chunks = await run_sync(engine.chunk_file, str(file_path))
            all_chunks.extend(chunks)
            files_indexed += 1
        except Exception:
            logger.debug("Failed to chunk %s, skipping", file_path, exc_info=True)

    logger.info("Produced %d chunks from %d files", len(all_chunks), files_indexed)

    # 5. Generate embeddings in batches
    if all_chunks:
        await _embed_chunks(all_chunks, embed_provider)

    # 6. Build CPG
    cpg_builder = CPGBuilder()
    cpg = await run_sync(
        cpg_builder.build_from_chunks,
        all_chunks,
        True,  # include_semantic_edges
        False,  # include_quality_edges (skip for Phase 1 speed)
        False,  # include_pattern_edges (skip for Phase 1 speed)
    )

    # 7. Build RAPTOR tree
    raptor = RaptorBuilder(cpg=cpg)
    await run_sync(raptor.build_from_chunks, all_chunks)

    # 8. Build chunks dict keyed by chunk.id
    chunks_dict: dict[str, SemanticChunkLike] = {chunk.id: chunk for chunk in all_chunks}

    elapsed_ms = int((time.monotonic() - start) * 1000)
    logger.info("Index built in %dms", elapsed_ms)

    return IndexResult(
        chunking_engine=engine,
        raptor_builder=raptor,
        cpg=cpg,
        cpg_builder=cpg_builder,
        embed_provider=embed_provider,
        chunks=chunks_dict,
        files_indexed=files_indexed,
        duration_ms=elapsed_ms,
    )


# ── Incremental update ─────────────────────────────────────────────────────


async def update_file(
    file_path: Path,
    state: ServerState,
) -> tuple[int, int, int]:
    """Re-chunk a single file and update RAPTOR + CPG.

    Returns ``(added, updated, removed)``.
    """
    # 1. Remove old chunks for this file
    old_chunk_ids = [
        cid
        for cid, chunk in state.chunks.items()
        if Path(chunk.file_path).resolve() == file_path.resolve()
    ]
    for cid in old_chunk_ids:
        await run_sync(state.cpg.remove_chunk, cid)
        del state.chunks[cid]

    removed = len(old_chunk_ids)
    added = 0

    file_exists = await run_sync(file_path.exists)
    if file_exists:
        # 2. Re-chunk
        new_chunks = await run_sync(state.chunking_engine.chunk_file, str(file_path))

        # 3. Embed new chunks
        if new_chunks:
            await _embed_chunks(new_chunks, state.embed_provider)

        # 4. Update CPG
        for chunk in new_chunks:
            await run_sync(state.cpg.add_or_update_chunk, chunk)
            state.chunks[chunk.id] = chunk
            added += 1

        # 5. Update RAPTOR
        if new_chunks:
            await run_sync(state.raptor_builder.update_from_changes, new_chunks)

    return added, 0, removed


# ── Private helpers ─────────────────────────────────────────────────────────


def _collect_source_files(
    root: Path,
    exclude_patterns: list[str],
    max_size: int,
) -> list[Path]:
    """Walk the repo and collect indexable source files. Sync — call via run_sync."""
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if should_exclude(path, exclude_patterns):
            continue
        if path.suffix.lower() in _BINARY_EXTENSIONS:
            continue
        try:
            if path.stat().st_size > max_size:
                continue
        except OSError:
            continue
        files.append(path)
    return files


async def _embed_chunks(
    chunks: list[SemanticChunkLike],
    provider: EmbeddingProvider,
) -> None:
    """Generate embeddings for all chunks in batches."""
    texts = [chunk.get_embedding_text(include_context=True) for chunk in chunks]

    for i in range(0, len(texts), _EMBED_BATCH_SIZE):
        batch_texts = texts[i : i + _EMBED_BATCH_SIZE]
        batch_chunks = chunks[i : i + _EMBED_BATCH_SIZE]
        embeddings = await provider.embed(batch_texts)
        for chunk, embedding in zip(batch_chunks, embeddings):
            chunk.set_embedding(embedding, provider.model_name)


def _create_embed_provider(config: ServerConfig) -> EmbeddingProvider:
    """Factory for embedding provider based on config."""
    from chuk_mcp_code_raptor.constants import EmbeddingProviderKind
    from chuk_mcp_code_raptor.indexing.providers.embeddings import (
        LocalEmbeddingProvider,
        NoOpEmbeddingProvider,
    )

    if config.embedding_provider == EmbeddingProviderKind.LOCAL:
        try:
            import sentence_transformers  # noqa: F401

            return LocalEmbeddingProvider()
        except ImportError:
            logger.warning(
                "sentence-transformers not installed, falling back to NoOpEmbeddingProvider"
            )
            return NoOpEmbeddingProvider()

    logger.warning(
        "Provider %s not yet implemented, using NoOpEmbeddingProvider",
        config.embedding_provider,
    )
    return NoOpEmbeddingProvider()

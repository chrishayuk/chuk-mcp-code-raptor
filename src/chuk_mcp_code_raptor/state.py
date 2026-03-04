"""Server state — lazy-initialized index, CPG, and RAPTOR tree.

This module holds the single source of truth for runtime state.
Tools call ``get_state()`` to access it. Tests can call ``initialize()``
with a custom config.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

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

logger = logging.getLogger(__name__)

ENV_PROJECT_PATH = "CODE_RAPTOR_PROJECT"


class ServerState:
    """Holds the indexed state for a single repository.

    All heavy objects are created lazily on first access via ``initialize()``.
    """

    def __init__(self, config: ServerConfig) -> None:
        self.config = config
        self.initialized: bool = False

        # Lazy — populated by initialize()
        self._project_info: ProjectInfo | None = None
        self._chunking_engine: ChunkingEngineLike | None = None
        self._raptor_builder: RaptorBuilderLike | None = None
        self._cpg: CodePropertyGraphLike | None = None
        self._cpg_builder: CPGBuilderLike | None = None
        self._embed_provider: EmbeddingProvider | None = None
        self._chunks: dict[str, SemanticChunkLike] = {}

    # ── Guarded properties ──────────────────────────────────────────────

    @property
    def project_info(self) -> ProjectInfo:
        if self._project_info is None:
            raise RuntimeError("ServerState not initialized — call initialize() first")
        return self._project_info

    @property
    def chunking_engine(self) -> ChunkingEngineLike:
        if self._chunking_engine is None:
            raise RuntimeError("ServerState not initialized — call initialize() first")
        return self._chunking_engine

    @property
    def raptor_builder(self) -> RaptorBuilderLike:
        if self._raptor_builder is None:
            raise RuntimeError("ServerState not initialized — call initialize() first")
        return self._raptor_builder

    @property
    def cpg(self) -> CodePropertyGraphLike:
        if self._cpg is None:
            raise RuntimeError("ServerState not initialized — call initialize() first")
        return self._cpg

    @property
    def embed_provider(self) -> EmbeddingProvider:
        if self._embed_provider is None:
            raise RuntimeError("ServerState not initialized — call initialize() first")
        return self._embed_provider

    @property
    def chunks(self) -> dict[str, SemanticChunkLike]:
        return self._chunks

    # ── Lifecycle ───────────────────────────────────────────────────────

    async def initialize(self) -> None:
        """Run the indexing pipeline. Idempotent — skips if already done."""
        if self.initialized:
            return

        logger.info("Initializing index for %s", self.config.target_repo)

        from chuk_mcp_code_raptor.indexing.pipeline import build_index
        from chuk_mcp_code_raptor.indexing.scanner import scan

        self._project_info = await scan(
            self.config.target_repo,
            self.config.exclude_patterns,
        )

        result = await build_index(self.config, self._project_info)

        self._chunking_engine = result.chunking_engine
        self._raptor_builder = result.raptor_builder
        self._cpg = result.cpg
        self._cpg_builder = result.cpg_builder
        self._embed_provider = result.embed_provider
        self._chunks = result.chunks

        self.initialized = True
        logger.info(
            "Index ready — %d files, %d chunks",
            result.files_indexed,
            len(result.chunks),
        )

    async def reinitialize(self) -> None:
        """Force a full rebuild (for the ``reindex`` tool)."""
        self.initialized = False
        self._chunks.clear()
        await self.initialize()


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_state: ServerState | None = None


def get_state() -> ServerState:
    """Return the initialized server state. Raises if no project has been set."""
    if _state is None:
        env_path = os.environ.get(ENV_PROJECT_PATH)
        if env_path:
            raise RuntimeError(
                f"{ENV_PROJECT_PATH} is set but state not initialized yet — call set_project first"
            )
        raise RuntimeError(
            "No project set — call the set_project tool first, "
            f"or set the {ENV_PROJECT_PATH} environment variable"
        )
    return _state


def has_state() -> bool:
    """Check whether a project has been initialized."""
    return _state is not None


def get_env_project_path() -> Path | None:
    """Return the project path from the environment, if set."""
    raw = os.environ.get(ENV_PROJECT_PATH)
    if raw:
        p = Path(raw).expanduser().resolve()
        if p.is_dir():
            return p
    return None


async def initialize_state(config: ServerConfig) -> ServerState:
    """Create and initialize the global server state."""
    global _state  # noqa: PLW0603
    _state = ServerState(config=config)
    await _state.initialize()
    return _state


def set_state(state: ServerState) -> None:
    """Replace global state (for testing)."""
    global _state  # noqa: PLW0603
    _state = state

"""Embedding provider protocol and implementations.

Strategy pattern: the pipeline calls ``provider.embed(texts)`` without
knowing which backend is active. Config selects the provider.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Any backend that can turn text into vectors."""

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a batch of texts."""
        ...

    @property
    def model_name(self) -> str:
        """Identifier for cache-invalidation when the model changes."""
        ...

    @property
    def dimension(self) -> int:
        """Embedding vector dimension."""
        ...


# ── Implementations ─────────────────────────────────────────────────────────


class NoOpEmbeddingProvider:
    """Fallback when sentence-transformers is not installed.

    Returns zero vectors. Search quality degrades but the server remains
    functional for structure-based tools (outline, dependencies, etc.).
    """

    MODEL_NAME = "noop"
    DIMENSION = 384

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * self.DIMENSION for _ in texts]

    @property
    def model_name(self) -> str:
        return self.MODEL_NAME

    @property
    def dimension(self) -> int:
        return self.DIMENSION


class LocalEmbeddingProvider:
    """sentence-transformers/all-MiniLM-L6-v2 embedding provider.

    The model is loaded lazily on first ``embed()`` call. The sync
    ``.encode()`` method runs in the default thread-pool executor so the
    event loop stays unblocked.
    """

    MODEL_NAME = "all-MiniLM-L6-v2"
    DIMENSION = 384

    def __init__(self) -> None:
        self._model: object | None = None

    def _ensure_model(self) -> None:
        """Load the model (sync — always called inside the executor)."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.MODEL_NAME)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._embed_sync, texts)

    def _embed_sync(self, texts: list[str]) -> list[list[float]]:
        self._ensure_model()
        embeddings = self._model.encode(texts, show_progress_bar=False)  # type: ignore[union-attr]
        return [emb.tolist() for emb in embeddings]

    @property
    def model_name(self) -> str:
        return self.MODEL_NAME

    @property
    def dimension(self) -> int:
        return self.DIMENSION

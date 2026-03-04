"""Test embedding providers."""

from __future__ import annotations

import pytest

from chuk_mcp_code_raptor.indexing.providers.embeddings import (
    NoOpEmbeddingProvider,
)


class TestNoOpEmbeddingProvider:
    def test_model_name(self) -> None:
        p = NoOpEmbeddingProvider()
        assert p.model_name == "noop"

    def test_dimension(self) -> None:
        p = NoOpEmbeddingProvider()
        assert p.dimension == 384

    @pytest.mark.asyncio
    async def test_embed_returns_correct_shape(self) -> None:
        p = NoOpEmbeddingProvider()
        texts = ["hello", "world"]
        result = await p.embed(texts)
        assert len(result) == 2
        assert all(len(vec) == 384 for vec in result)

    @pytest.mark.asyncio
    async def test_embed_returns_zeros(self) -> None:
        p = NoOpEmbeddingProvider()
        result = await p.embed(["test"])
        assert all(v == 0.0 for v in result[0])

    @pytest.mark.asyncio
    async def test_embed_empty_list(self) -> None:
        p = NoOpEmbeddingProvider()
        result = await p.embed([])
        assert result == []


class TestLocalEmbeddingProvider:
    @pytest.mark.asyncio
    async def test_embed_if_available(self) -> None:
        """Test LocalEmbeddingProvider only if sentence-transformers is installed."""
        try:
            from chuk_mcp_code_raptor.indexing.providers.embeddings import (
                LocalEmbeddingProvider,
            )

            p = LocalEmbeddingProvider()
            assert p.model_name == "all-MiniLM-L6-v2"
            assert p.dimension == 384

            result = await p.embed(["hello world"])
            assert len(result) == 1
            assert len(result[0]) == 384
            # Should NOT be all zeros
            assert any(v != 0.0 for v in result[0])
        except ImportError:
            pytest.skip("sentence-transformers not installed")

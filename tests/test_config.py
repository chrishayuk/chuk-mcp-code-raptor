"""Test ServerConfig validation and defaults."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from chuk_mcp_code_raptor.config import ServerConfig
from chuk_mcp_code_raptor.constants import (
    DEFAULT_MAX_RESULTS,
    DEFAULT_TOKEN_BUDGET,
    EmbeddingProviderKind,
)


class TestServerConfig:
    def test_minimal_config(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        assert config.target_repo == tmp_path
        assert config.embedding_provider == EmbeddingProviderKind.LOCAL
        assert config.summarization_provider is None

    def test_defaults(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        assert config.default_max_results == DEFAULT_MAX_RESULTS
        assert config.default_token_budget == DEFAULT_TOKEN_BUDGET
        assert ".git" in config.exclude_patterns

    def test_custom_values(self, tmp_path: Path) -> None:
        config = ServerConfig(
            target_repo=tmp_path,
            embedding_provider=EmbeddingProviderKind.OPENAI,
            default_max_results=20,
        )
        assert config.embedding_provider == EmbeddingProviderKind.OPENAI
        assert config.default_max_results == 20

    def test_missing_target_repo_raises(self) -> None:
        with pytest.raises(ValidationError):
            ServerConfig()  # type: ignore[call-arg]

    def test_serialization_round_trip(self, tmp_path: Path) -> None:
        config = ServerConfig(target_repo=tmp_path)
        data = config.model_dump()
        restored = ServerConfig.model_validate(data)
        assert restored.target_repo == config.target_repo
        assert restored.embedding_provider == config.embedding_provider

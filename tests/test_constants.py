"""Test that all enums and constants are properly defined."""

from __future__ import annotations

from chuk_mcp_code_raptor.constants import (
    DEFAULT_MAX_FILE_SIZE_BYTES,
    DEFAULT_MAX_RESULTS,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_TOKEN_BUDGET,
    DEFAULT_EXCLUDE_PATTERNS,
    INDEX_DIR_NAME,
    SERVER_NAME,
    SERVER_VERSION,
    EmbeddingProviderKind,
    QueryLevel,
    QueryType,
    SymbolKind,
    SummarizationProviderKind,
    ToolGroup,
)


class TestEnumValues:
    """Ensure enums have the expected members — catches accidental renames."""

    def test_tool_group(self) -> None:
        assert set(ToolGroup) == {
            ToolGroup.ORIENT,
            ToolGroup.FIND,
            ToolGroup.UNDERSTAND,
            ToolGroup.MAINTENANCE,
        }

    def test_symbol_kind(self) -> None:
        assert SymbolKind.CLASS.value == "class"
        assert SymbolKind.FUNCTION.value == "function"
        assert len(SymbolKind) == 8

    def test_query_level(self) -> None:
        assert QueryLevel.CHUNK.value == "chunk"
        assert QueryLevel.REPOSITORY.value == "repository"
        assert len(QueryLevel) == 4

    def test_query_type(self) -> None:
        assert QueryType.ARCHITECTURAL.value == "architectural"
        assert len(QueryType) == 6

    def test_embedding_provider_kind(self) -> None:
        assert EmbeddingProviderKind.LOCAL.value == "local"
        assert len(EmbeddingProviderKind) == 3

    def test_summarization_provider_kind(self) -> None:
        assert len(SummarizationProviderKind) == 3

    def test_enums_are_str_enums(self) -> None:
        """All enums inherit from str so they serialize to JSON naturally."""
        assert isinstance(ToolGroup.ORIENT, str)
        assert isinstance(SymbolKind.CLASS, str)
        assert isinstance(QueryLevel.CHUNK, str)


class TestConstants:
    def test_defaults_are_sensible(self) -> None:
        assert DEFAULT_MAX_RESULTS > 0
        assert DEFAULT_TOKEN_BUDGET > 0
        assert DEFAULT_TIMEOUT_SECONDS > 0
        assert DEFAULT_MAX_FILE_SIZE_BYTES > 0

    def test_server_identity(self) -> None:
        assert SERVER_NAME == "chuk-mcp-code-raptor"
        assert SERVER_VERSION == "0.1.0"

    def test_index_dir(self) -> None:
        assert INDEX_DIR_NAME == ".raptor"

    def test_exclude_patterns_has_git(self) -> None:
        assert ".git" in DEFAULT_EXCLUDE_PATTERNS
        assert "node_modules" in DEFAULT_EXCLUDE_PATTERNS

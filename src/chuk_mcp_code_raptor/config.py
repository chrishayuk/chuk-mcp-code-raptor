"""Server configuration — single Pydantic model, no scattered env reads."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from chuk_mcp_code_raptor.constants import (
    DEFAULT_EXCLUDE_PATTERNS,
    DEFAULT_MAX_FILE_SIZE_BYTES,
    DEFAULT_MAX_RESULTS,
    DEFAULT_TOKEN_BUDGET,
    EmbeddingProviderKind,
    SummarizationProviderKind,
)


class ServerConfig(BaseModel):
    """All tunable knobs for the server, validated at startup."""

    # Required ---------------------------------------------------------------
    target_repo: Path = Field(
        description="Absolute path to the repository to index",
    )

    # Providers --------------------------------------------------------------
    embedding_provider: EmbeddingProviderKind = Field(
        default=EmbeddingProviderKind.LOCAL,
        description="Which embedding backend to use",
    )
    summarization_provider: SummarizationProviderKind | None = Field(
        default=None,
        description="Which summarization backend to use (None = no summaries)",
    )

    # Search defaults --------------------------------------------------------
    default_max_results: int = Field(default=DEFAULT_MAX_RESULTS)
    default_token_budget: int = Field(default=DEFAULT_TOKEN_BUDGET)

    # Indexing ---------------------------------------------------------------
    exclude_patterns: list[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDE_PATTERNS))
    max_file_size_bytes: int = Field(default=DEFAULT_MAX_FILE_SIZE_BYTES)

    model_config = {"arbitrary_types_allowed": True}

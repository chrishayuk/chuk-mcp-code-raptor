"""Summarization provider protocol and implementations.

Strategy pattern: the RAPTOR builder calls ``provider.summarize(chunks, summary_type)``
to generate summaries for parent nodes in the hierarchy.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SummarizationProvider(Protocol):
    """Any backend that can summarize code chunks."""

    async def summarize(self, texts: list[str], summary_type: str) -> str:
        """Generate a summary of the given texts for the specified summary type."""
        ...

    @property
    def model_name(self) -> str:
        """Identifier for cache-invalidation when the model changes."""
        ...

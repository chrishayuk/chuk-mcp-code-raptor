"""Test async bridge utility."""

from __future__ import annotations

import pytest

from chuk_mcp_code_raptor.utils.async_bridge import run_sync


def _sync_add(a: int, b: int) -> int:
    return a + b


def _sync_greet(name: str, greeting: str = "Hello") -> str:
    return f"{greeting}, {name}!"


class TestRunSync:
    @pytest.mark.asyncio
    async def test_positional_args(self) -> None:
        result = await run_sync(_sync_add, 3, 4)
        assert result == 7

    @pytest.mark.asyncio
    async def test_keyword_args(self) -> None:
        result = await run_sync(_sync_greet, "World", greeting="Hi")
        assert result == "Hi, World!"

    @pytest.mark.asyncio
    async def test_default_kwargs(self) -> None:
        result = await run_sync(_sync_greet, "World")
        assert result == "Hello, World!"

    @pytest.mark.asyncio
    async def test_exception_propagates(self) -> None:
        def _raise() -> None:
            raise ValueError("test error")

        with pytest.raises(ValueError, match="test error"):
            await run_sync(_raise)

"""Async bridge for calling synchronous chuk-code-raptor APIs.

Every sync call to ChunkingEngine, RaptorBuilder, CPGBuilder, or
sentence-transformers goes through ``run_sync`` so the event loop
stays unblocked.
"""

from __future__ import annotations

import asyncio
import functools
from typing import Any, Callable, TypeVar

T = TypeVar("T")


async def run_sync(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run a synchronous function in the default thread-pool executor."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        functools.partial(func, *args, **kwargs),
    )
